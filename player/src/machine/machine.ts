// Timeline state machine core (docs/plan.md Phases 3-4, 13). Pure TypeScript:
// no DOM, no imports beyond ./types, ./choicetext, ./texttags, ./sound,
// ./pathback, ./choicereach and ./wholeroutes. Commands in, state out; time
// enters through an injected Scheduler so tests are deterministic.
//
// Seen set (Phase 13): `visited` is the set of item indices that have been
// SHOWN, and it is the source of truth for "seen". MARKING RULE — an item is
// marked the moment it becomes current, by whatever route to it: a forward
// advance, a skip step, a route entered by `choose()`, a `goTo()` bookmark
// click or a restore. The wheel and `e` mark nothing: they only ever show
// seen screens (the timeline below).
// Seeing a decision marks nothing: its routes are ordinary items. The route
// ROW's seen mark is a different, narrower thing than this set: it is
// `played` — the routes the reader was actually routed into (docs/plan.md
// Phase 16, Branches).
//
// Timeline (docs/plan.md Phase 27): the wheel walks the STORY ORDER, not a
// record of what was shown. A step goes to the neighbouring screen in the
// item array as the story flows: through a decision it follows the route
// LAST PICKED there (`lastPick`, persisted; with none known, the longest
// route holding seen content). A decision's choice screen is a step of its
// own, passed through like any screen and shown with the walk's route
// highlighted (`ChoiceView.walkRoute`); a returning route leads back to its
// choice screen and on along the continuing route; a continuing route's end
// joins at `continueAt`, as does a `continue` route's (whatever play-all's
// flow does there); an ending route's end stops the walk. A pure
// choice (no continuing route) closes past its menu region once every route
// has played, so each of its routes leads back to its choice screen and on
// past the region, whatever its `result`. Route frames are not stored per screen:
// an item's frames are its enclosing route spans (`framesAround`), which
// spans that nest or are disjoint make unique. The wheel shows only seen
// screens: forward, an unseen one stops it; back, it passes over unseen
// screens (content added since the reader passed, or skipped by a jump) to
// the nearest seen one, and stays when none lies behind; back through a
// join it follows the route last picked there whenever that route holds
// anything read, its end seen or not (docs/plan.md Phase 39). It marks
// nothing seen or played, answers nothing, and reading on from where it
// stopped simply continues from there.
// `e` goes to the furthest screen read in story order: the highest seen item,
// with its enclosing frames. The played-this-pass record (`passPlayed`,
// docs/plan.md Phase 22) rewinds with the walk: a walked-to screen shows the
// record as it stood when the walk began minus every decision at or after
// the screen (enclosing decisions keep theirs, plus the routes enclosing the
// screen), so reading on from before a decision plays its routes again; a
// route entered afresh drops the records of the decisions it holds
// (`forgetPassInside`, Phase 63 item 8b). The cumulative `played` /
// `completed` records (seen marks, return row) never rewind.
//
// Transition kind (`MachineState.transition`): the same funnel that marks an
// item also records HOW it became current — `advance` for the forward step
// (a space press or the auto timer moving one item on, the join or close
// that step reaches, and a route entered by a pick, play-all's auto-pick or
// a following decision) and for an item entered as new reading (a `u`
// landing, a URL start), `nav` for every other route to it (a wheel or `e`
// replay, a bookmark `goTo()` or restore, a branch-map jump into a route,
// skip's dwell step, and the load-time landing). Timing is identical either way; the renderer
// reads the kind with `cursor` and `frontier` so a re-read below the seen
// edge plays its video while scrubbing back over the same items holds
// posters (docs/content-format.md, "Timing").
//
// Arrival kind (`Machine.arrival`, docs/plan.md Phase 47): `showItem` and
// `showScreen`, the only ways the screen on show changes after the load,
// also record how the reader arrived, for the sound (`read`, `skip`, `walk`
// or `jump`), and number each arrival.
// The target sound (`Machine.targetSound`) resolves music and ambience back
// along the wheel's own path (`stepBack`); machine/sound.ts keeps the
// answers. A `text` item's picture (`Machine.visualIndexAt`) resolves back
// along the same path (docs/plan.md Phase 60 item 9r); machine/pathback.ts
// walks and keeps both.
//
// `frontier` stays in `MachineState` as a DERIVED legacy value for the
// renderer and for resume persistence: 1 past the highest index ever shown.
// Where the seen set is a contiguous prefix from 0 — every manifest without
// branches, and a first play-through of one — that is also the smallest index
// not visited, i.e. precisely the old frontier; where routes have left holes
// (items seen inside some other route) it keeps the legacy rule instead of a
// prefix that would fall behind content the reader has seen. The authoritative
// set is `visitedList()`.
//
// Branch decisions (docs/content-format.md, "Branches"): a decision fires on
// the FORWARD SETTLE of its `after` item — on the press or auto-advance that
// completes it, never on navigation onto it. A firing decision either pauses
// (`MachineState.choice`, answered by `choose()` / `chooseContinue()`; space
// and bookmark jumps are inert while it is open, tab and `a` only switch
// their mode for after the answer, the wheel and `e` walk on and leave it)
// — with `settings.playAllRoutes` the choice
// answers itself on screen after a countdown, taking the shortest
// not-yet-played route (the continuing route last), and once every route
// has played the decision resolves past itself unshown. A stack of open decision contexts
// gives nesting: a route's end pops its frame, proceeds to `continueAt`, or
// re-opens that decision to offer the routes still unplayed. A pure-choice
// decision (no `continuingRoute`) whose every route has played does not
// re-open: it CLOSES and flow continues past the whole menu region — max
// route end + 1, the Ren'Py fall-through (docs/plan.md Phase 13). It does so
// at a route's end; come to again at its `after` item, with every route
// played, it is asked with `playAllRoutes` off (docs/plan.md Phase 69 item 8d).
//
// Shared spans (docs/content-format.md, "Branches"; docs/plan.md Phase 60
// item 9f): a route with `then` goes on at its end into a span of its own
// decision or of one enclosing it, laid out once after the routes. The
// route's frame stays open through the span (`currentSpan`: the span of
// its route's `then` chain holding the cursor), so the route pill, `u`,
// the played mark and a save are the route's, and a reload keeps it; the
// frames of the span's decision and of every decision inside it close on
// the way in (`closeInside`). At the span's end the route completes and
// the span's `result` acts at the span's decision as a route's would
// (`endSpan`), or, for a span with its own `then` (1.16.0), the reading
// goes on into the span that names, the lead route's frame still open.
// The wheel walks a span after the route that led into it (`leadInto`,
// Phase 61 item 13c): the one the reading came in by, or the one a walk
// or a jump landed in on its way (a span walked or jumped into keeps the
// lead it had), else the last-picked route reaching it (`spanLead`).
// Under Play all routes a span another route of this pass
// has reached already is skipped through by a burst of its own
// (`spanSkip`, `MachineState.readAgain`), and the end of a span a nested
// route led into first offers again the innermost decision between them
// with a route unplayed this pass, the routes holding it reopened
// (`spanReturn`, item 9i2). The walk out goes the way the reading came
// in (Phase 61 item 13b): from a decision inside a span to the route that
// led into that span (`ledFrom`, `enteredBy`), not to the span's own
// decision, so a nested route reaching a span whose decision's route
// goes on into another span is offered again too.
//
// A span may hold decisions (docs/plan.md Phase 61 item 12): one inside a
// span fires as a nested decision does, its frames pushed over the lead
// route's, and is one decision whichever route led in (`holderAt`: the
// narrowest route or span holding an item, for `framesAround` and the
// walks). A route inside a span may name in `then` a span of any decision
// enclosing it, through spans as through routes. A play-all skip through
// a span read already this pass passes each decision inside it as
// play-all passes one every route of which has played this pass.
//
// Whole routes (docs/content-format.md, "Branches"; docs/plan.md Phase 69
// item 2): under Play all routes a decision that follows an earlier pick
// takes that pick's route unshown, as with the setting off, and a choice
// some later decision tests is FOLLOWED: its route ends join and read on to
// the last item it matters at (its reach, ./choicereach.ts), and only there,
// or where the story ends sooner, is it offered again. Every forward step of
// such a story goes through one loop (`goForward`), which takes the step
// the story takes, `working` so that nothing shows, looks at where it came
// (`Landing`), and then shows it, passes it as read this pass (`reads`), or
// turns aside (`turnAside`): to a test's route nobody else comes to (a
// detour), back to a choice with routes left, or on from where a route
// turned back short of something unread (an exit). What it passed is one
// jump for the reader, landing an item before the new content, and a link
// for the wheel (`jumps`). Whatever moves the reader makes, reading on comes
// to all of it (item 2d): the record is cut back to where the wheel stands
// (`walkedRecord`), a jump has the routes it left half read offered again
// (`offerHalfway`, in every story), and turning the setting off keeps the
// record for turning it on (`park`). A choice no
// decision tests keeps the flow described above, to the item, and a story
// without such decisions never enters the loop.
//
// Skip mode (tab) paces by pictures (docs/plan.md Phase 18): a `text` item
// takes ZERO time — the renderer hides the caption while skipping — so one
// settings.skipDwellMs passes per picture or video still, regardless of
// media. Every line is still walked (shown, marked seen, checked against
// every stop rule), so a burst can stop ON a line,
// which then shows normally. With skip_all off it ends when the cursor moves onto the first
// never-shown item (which is then shown normally); with skip_all on it marks
// items seen as it shows them and ends when nothing unseen is left to visit.
// Inside a branched manifest a skip visits items in PLAY order, and it PAUSES
// at a decision (docs/plan.md Phase 16): reaching an unresolved decision's
// `after` item opens the choice and ends the burst — `skipAll` governs only
// unseen stops — and the pick does not resume it by itself (a skip burst
// never auto-resumes). `playAllRoutes` remains the no-stop path.
// Tab ON an open choice (docs/plan.md Phase 43) turns skip on without
// moving anything: the mode is ARMED (`skipArmed`) until the reader's
// answer, whose first shown item then starts the burst exactly as a Tab
// pressed there would — or, with nothing seen ahead and `skipAll` off or
// nothing ahead at all, turns the mode back off. Every real flip of the mode — the burst
// running or armed, versus neither — is reported once (`onSkipChange`).
// `skipPlaysVideos` (Phase 18) makes a burst play each video it reaches for
// the video's own time bound instead of one dwell; Space aborts it and the
// burst goes on.

import { choiceReach } from "./choicereach";
import {
  AUTO_PICK_SHOW_MS,
  choiceCountdownMs,
  choiceRowCount,
  choiceScreenText,
} from "./choicetext";
import { createPathLookup, type PathLookup } from "./pathback";
import {
  ambienceOf,
  createSoundResolver,
  hasItemAudio,
  musicOf,
  SILENCE,
  type SoundResolver,
} from "./sound";
import { heldLength, shownLength, type TextPart, textParts } from "./texttags";
import type {
  AnimationItem,
  Arrival,
  ArrivalKind,
  AudioTrack,
  AutoPickView,
  Branch,
  ChoiceRoute,
  ChoiceView,
  ContextFrame,
  EndCard,
  FollowDetour,
  FollowExit,
  FollowedChoice,
  FollowRecord,
  Item,
  JumpView,
  MachineContext,
  MachinePlace,
  MachineSettings,
  MachineState,
  MachineWords,
  ManifestAudio,
  PickChange,
  Route,
  RouteResult,
  RouteSet,
  Scheduler,
  SegmentView,
  SharedSpan,
  TargetSound,
  TransitionKind,
  VideoItem,
  VideoSegment,
  WholeRoutesView,
} from "./types";
import {
  createReadRuns,
  type FollowTables,
  firstFrom,
  followTables,
  NOTHING_FOLLOWED,
  type PartOf,
  type TestRoute,
} from "./wholeroutes";

export interface MachineOptions {
  items: readonly Item[];
  settings: MachineSettings;
  /**
   * The manifest's branch table (docs/content-format.md, "Branches"). Each
   * decision is resolved to item INDICES once, here: `after`, every route's
   * `start` / `end`, `continuingRoute` and `continueAt` become positions.
   * The content validator has already rejected a malformed table, so the
   * machine only defends itself against references that do not resolve: a
   * decision with an unresolvable reference is dropped rather than guessed,
   * and the surrounding items play linearly. Absent is a linear novel.
   */
  branches?: readonly Branch[];
  /**
   * Persisted frontier from a previous session: the first never-shown
   * item, one past the last item the reader saw. The machine then starts
   * on that last seen item (frontier - 1), the resume position.
   * Out-of-range values clamp. Ignored when `resumeContext` is present,
   * which carries that position plus the route-play context.
   */
  resumeFrontier?: number;
  /**
   * Restored route-play context (`exportContext()`), the Phase 13 form of a
   * resume: the seen set, the open decision stack, the routes played,
   * completed and played this pass per decision, and the last pick at each
   * decision — the load starts on `lastShown` (with `choice`, that
   * decision's choice screen is up again, and play-all counts it down
   * again). A context predating `completedRoutes`
   * restores with nothing completed (see `MachineContext`): the conservative
   * reading, the return row simply stays hidden until the continuing route
   * is finished once. Like the frontier resume that landing counts as
   * settled, and arriving inside a route whose decision was never answered
   * fires nothing: decisions fire only on the forward settle of their
   * `after` item.
   */
  resumeContext?: MachineContext;
  /**
   * The item to open at for this load (`index.html#start=<id>`,
   * docs/plan.md Phase 46), in place of the resume landing. The restore
   * (`resumeContext`) brings everything else — the seen set, the routes
   * played, completed and played this pass, the last picks — and the item
   * is then entered as `jumpToUnseen()` enters its target: the open frames
   * become the item's enclosing route frames, each of those routes marked
   * played and made its decision's last pick, the played-this-pass record
   * keeps only the decisions before the item, and the item is shown as a
   * forward read (seen, unsettled, its media playing). A stored open
   * choice is not reopened, and nothing before the item is marked seen
   * (a first load does not see item 0). An index that is not a position
   * in `items` is ignored.
   */
  startAt?: number;
  /**
   * Auto-forward mode (docs/plan.md Phase 13b; docs/player.md, "Auto-forward"). ABSENT
   * OR FALSE means manual — the documented default: no hold timer is
   * armed, items wait for `advance()` / the wheel / skip mode, and
   * nothing auto-advances until `setAutoAdvance(true)` (the `a` key).
   * True starts in auto-forward immediately.
   */
  autoAdvance?: boolean;
  /**
   * The manifest's sound (docs/content-format.md, "Audio"): the machine
   * reads only its tracks' lengths, for the voice hold
   * (`setVoiceAudible`). Absent: no item waits for a voice.
   */
  audio?: ManifestAudio;
  /** Defaults to the global setTimeout/clearTimeout. */
  scheduler?: Scheduler;
  /**
   * Test only (render/timescale.ts): the auto-forward text hold and the
   * Play all countdown are multiplied by it; media gates, voice lines and
   * the picked row's highlight keep their real lengths. Absent: 1, the
   * real constants.
   */
  timeScale?: number;
  /**
   * The words the reader is shown (docs/plan.md Phase 56 item 3): the
   * text holds and a choice screen's prompt, labels and countdown read
   * them. Absent: the manifest's own.
   */
  words?: MachineWords;
}

export interface Machine {
  getState(): MachineState;
  /**
   * Index of the item whose visual to render, `items[visualIndex()]`:
   * `visualIndexAt(cursor)`.
   */
  visualIndex(): number;
  /**
   * Index of the item whose visual item `index` shows (docs/content-format
   * .md, "Text items"): `index` for a media item; for a `text` item the
   * nearest media item at or before it on the path the wheel walks back
   * (through the route last picked at each decision; with none known, the
   * wheel's own choice), whose visual keeps looping underneath the chain.
   * So the line at a join shows the picture the reader's route left on
   * screen, and a bookmark's or a reload's line the one reading showed.
   * An index outside the manifest comes back as it is.
   */
  visualIndexAt(index: number): number;
  /**
   * The text item whose `layers` the picture under the cursor is drawn
   * with: `layersIndexAt(cursor)`.
   */
  layersIndex(): number;
  /**
   * The text item whose `layers` item `index` shows over its picture
   * (docs/content-format.md, "Sprites over the reader's picture"): the
   * nearest item at or before `index` on `visualIndexAt`'s path that is a
   * picture item or a text item with `layers`, when it is such a text
   * item; -1 when it is a picture item, when there is none, for a picture
   * item `index` and for an index outside the manifest. render/layers.ts
   * `stackItem` draws the picture with them.
   */
  layersIndexAt(index: number): number;
  /**
   * The item before item `index` on the path the wheel walks back
   * (`visualIndexAt`'s path: through the route last picked at each
   * decision, with none known the wheel's own choice; a choice screen on
   * the way passed through), or -1 at the start or for an index outside
   * the manifest. A text box's run is read back along it
   * (render/boxes.ts), so it holds the lines read on the reader's path.
   */
  pathBack(index: number): number;
  /**
   * Sorted copy of the seen set — every item index that has been shown,
   * across every route visited (docs/plan.md Phase 13); `MachineState.
   * frontier` is the derived legacy value. Its cost grows with the set:
   * a save on every screen change takes the set's growth instead
   * (`seenSince`, docs/plan.md Phase 46).
   */
  visitedList(): number[];
  /**
   * Route-play context (an export file, a bookmark restore's merge, the
   * map's marks): `lastShown` (the item on screen),
   * `visitedList()`, the open decision stack, the routes played, completed
   * and played this pass per decision, the last pick at each decision, and
   * the open choice screen's decision — all JSON-safe.
   * `MachineOptions.resumeContext` restores all of it; `importContext()`
   * all but the open choice. It is in array
   * POSITIONS (item, resolved-decision and route indices); storage never
   * holds this form — `storage/ids.ts` converts it to the id-keyed save
   * and back against the manifest being played, so a content update
   * (a prequel, a new route, a reorder) keeps saves valid.
   */
  exportContext(): MachineContext;
  /**
   * `exportContext()` without `visited` (docs/plan.md Phase 46): what a
   * save on every screen change writes, and what a bookmark keeps. Its
   * cost is bounded by the manifest's decisions, not by how much has been
   * read; the seen set reaches storage as it grows (`seenSince`). On a
   * timed item (`moveOn`, docs/content-format.md "Timing") it is the
   * place of the stop before it, so a reload or a bookmark lands there;
   * `openFrames()` keeps the frames open now.
   */
  exportPlace(): MachinePlace;
  /**
   * The route frames open now, outermost first (the route pill, the
   * trace): `exportPlace().stack` but on a timed item past a join, where
   * the place is the stop before it, in the route the reading came from.
   */
  openFrames(): readonly ContextFrame[];
  /**
   * The seen set's growth (docs/plan.md Phase 46): the item indices that
   * joined it from position `from` of its join log on, each once, in the
   * order they joined. A load's restored set is not logged — only what is
   * seen after it (the landing included when the restored set lacked it)
   * and what a restore (`importContext`) adds. A caller keeps its own
   * position and moves it on by the length returned, so each save hands
   * storage just the newly seen items.
   */
  seenSince(from: number): readonly number[];
  /**
   * True while the open choice is a screen the wheel or the branch map
   * walked onto (browsing: play-all leaves it), false on one opened by
   * reading or a reload, and with no choice open.
   */
  walkedChoice(): boolean;
  /**
   * The bookmark-restore move: replaces the seen set, decision stack,
   * played, completed and played-this-pass routes and last picks with a
   * stored context (an absent `passRoutes` reads as its `playedRoutes`) and
   * shows its `lastShown` item; a stored `choice` is not reopened. The
   * arrival is UNSETTLED, like `goTo()`, and fires no decision. Like
   * `exportContext()` it takes positions: a bookmark's id-keyed context is
   * converted by `storage/ids.ts` first.
   */
  importContext(context: MachineContext): void;
  /** Receives every state change; returns an unsubscribe function. */
  subscribe(listener: (state: MachineState) => void): () => void;
  /**
   * How the reader reached the screen on show (`ArrivalKind`; docs/plan.md
   * Phase 47, item 4): `read`, `skip`, `walk` or `jump`, and its number.
   * The number grows by one on every arrival, also at the same item again,
   * and stays on a re-emit (a settle, a choice opening, a skip or settings
   * flip), so a subscriber compares it to tell an arrival from a re-emit.
   * The object is the same until the next arrival. Not in `MachineState`,
   * whose shape stays as it was.
   */
  arrival(): Arrival;
  /**
   * What should sound on the screen on show (`TargetSound`;
   * docs/content-format.md, "What plays at an item"), computed when asked
   * and kept for the arrival (the same object until the next one), so a
   * subscriber that ignores skip arrivals costs nothing during a burst.
   *
   * - `music` and `ambience`, each separately: the value set by the
   *   nearest item at or before the item on show, following the story back
   *   along the path the wheel walks (through the route last picked at each
   *   decision, over unseen items too); silence when nothing sets it back
   *   to the start. So a route's first item inherits from its decision's
   *   `after` item, a join from the route last picked there, and an item
   *   setting both pins them.
   * - `voice`: the item on show's own voice line.
   * - `videoSound`: the soundtrack of the video the screen shows
   *   (`visualIndex()`), on the video item and its text chain.
   *
   * A choice screen, play-all's countdown and the end card stand over an
   * item and give that item's target: a choice opened by reading, or the
   * end card, is no arrival and changes nothing. A manifest whose items
   * carry no `audio` gets the silent target and builds nothing for sound.
   */
  targetSound(): TargetSound;
  /**
   * Space press. In MANUAL mode — the player's start — one press is one
   * step: the current item's wait ends AND the cursor moves on the same
   * press (docs/plan.md Phase 16, "one action means one step"). In
   * AUTO-forward the press turns auto-forward OFF and moves nothing
   * (docs/plan.md Phase 18): the pending hold is cancelled, the reader stays
   * on the item, and the next press steps under the manual rule. During
   * skip mode the press stops the burst ON the item under the cursor — the
   * reader meant this one — so it settles without moving (and auto-forward,
   * if on, turns off like any Space in auto); except while skip
   * PLAYS a video (`settings.skipPlaysVideos`), where the press aborts the
   * video and the burst carries on with its next step.
   * Settling the item a decision hangs off is what fires that decision.
   * Where the story ends the press settles the item and moves nothing: the
   * last item, and a route's last item once a pure choice's menu has
   * closed there (docs/plan.md Phase 43; the next item belongs to another
   * route, reached only through its decision).
   * Inert while a choice is open, a walked-to one included: only `choose()`
   * and `chooseContinue()` answer it — except that a play-all auto-pick on
   * the choice is taken at once, and as Space it stops skip: a mode armed
   * on that choice (`toggleSkip()`) or carried by a burst turns off rather
   * than running after the pick. From a screen the wheel walked to it
   * simply reads on from there.
   */
  advance(): void;
  /**
   * Right (docs/plan.md Phase 49, docs/content-format.md "Video segments"):
   * where a manual Space would step a video's segments — the last item of
   * its chain, its visual a video with `segments`, the stage playing it
   * (`setVideoClock`) — steps to the next segment exactly as Space does
   * (first one after the video's time, then by index), but never leaves
   * the item: on the last segment, or with no segment starting after the
   * time, it does nothing. Inert, with no emit, anywhere else, and in
   * auto-forward, skip, on an open choice or an auto-pick, where Space
   * never steps segments either (the arrows only step; they do not take
   * over Space's other jobs, such as turning auto-forward off).
   */
  segmentForward(): void;
  /**
   * Left: under the same conditions as `segmentForward()`, steps to the
   * previous segment — before any step, the one before the segment the
   * video's time is in (`startSeconds <= time < endSeconds`), or, with the
   * time in no segment, the last one starting before the time; after a
   * step, the one before the active segment. With none it does nothing.
   */
  segmentBack(): void;
  /**
   * Wheel step back one screen in STORY ORDER (docs/plan.md Phase 27; the
   * header's "Timeline"): an item with its enclosing route frames, or a
   * decision's choice screen with the walk's route highlighted
   * (`ChoiceView.walkRoute`), the current seen marks and the return-row
   * rule. Through a decision the walk follows the last pick there. A step
   * shows only seen screens (an unseen neighbour, or none, leaves the
   * position as it is), answers nothing, marks nothing seen or played, and
   * leaves any open choice. It puts back the played-this-pass record as of
   * the screen (docs/plan.md Phases 22, 27), so reading on from before a
   * decision plays its routes again. An item arrival is unsettled, like
   * `goTo()`. During skip mode, exits skip mode and still performs the
   * step.
   */
  wheelBack(): void;
  /**
   * Wheel step forward one screen in story order, stopping before an unseen
   * one, so it ends at the furthest point read; otherwise as `wheelBack()`.
   */
  wheelForward(): void;
  /**
   * Tab press: toggles skip mode. While on, every picture or video still
   * advances after `settings.skipDwellMs` regardless of animation/video,
   * and a `text` item after zero time (its caption hidden; docs/plan.md
   * Phase 18) — still shown, marked seen and recorded, so the burst can
   * stop ON a line; media never gates. With `settings.skipPlaysVideos` on,
   * a video instead plays its whole plan (its time bound, `videoGateMs`)
   * before the burst moves on through its chain's zero-time lines. With `settings.skipAll` off skip never reveals unseen content
   * (docs/plan.md Phase 18): the burst steps only onto seen items and ends
   * ON the last seen one before the frontier, which is then shown normally;
   * a press with nothing seen ahead does nothing at all, and so does a press
   * where the story ends (the last item, or a route's last item once a pure
   * choice's menu has closed there; docs/plan.md Phase 43). With it on
   * the mode continues through unseen items, marking them seen, and ends
   * when nothing unseen is left to visit. A decision reached during a skip
   * STOPS the burst: the choice opens (`skipping` ends) and the reader
   * picks — the pick never resumes the burst by itself (docs/plan.md Phase
   * 16). Only `settings.playAllRoutes` auto-resolves inside a skip instead:
   * the mode stays on over its auto-pick and runs on from the route entered.
   *
   * On an open choice (docs/plan.md Phase 43) the press moves nothing and
   * the choice stays open: it ARMS skip for after the answer, and a second
   * press disarms it. The answer — `choose()`, `chooseContinue()` or
   * play-all's elapsed auto-pick — then starts the burst on the first item
   * it shows, as if Tab were pressed just after it; with nothing seen ahead
   * there (and `skipAll` off), or where the story ends, the mode turns off
   * instead. An answer that
   * opens another choice keeps it armed for that one. Leaving the choice
   * unanswered (a wheel notch, even one with nowhere to go; `e`, `u`, a map
   * click, a restore) or Space taking a play-all auto-pick disarms it. `MachineState.skipping` stays false
   * while armed; `onSkipChange` reports the mode.
   */
  toggleSkip(): void;
  /**
   * `e` press: go to the furthest screen read in story order (docs/plan.md
   * Phase 27): the highest seen item, with its enclosing route frames,
   * arriving as a wheel step does. It moves only when reading passes it;
   * a no-op when already there. It finds no unseen content.
   */
  jumpToEnd(): void;
  /**
   * `u` press: go to the NEXT UNSEEN content wherever it is (docs/plan.md
   * Phase 18, "Reach unseen content from anywhere"). The target is the
   * first unseen item in array (reading) order after the cursor, wrapping
   * round to earlier content, among the items a reader could reach there:
   *
   * - Not the reader's own continuation: the unseen run a plain forward
   *   step would show next (Space reads it), nor the routes of an
   *   untouched decision the next step opens (the reader picks there).
   * - An item inside routes only when every enclosing decision's `after`
   *   item has been seen (the reader got to that decision).
   * - Not content behind an unpassed decision: past a decision's menu
   *   region (in the same enclosing route) while no route joining at its
   *   `continueAt` (the continuing route, or a `"continue"` one) has been
   *   completed, or for a pure choice, while a route is unplayed — the
   *   machine itself only flows there after that.
   *
   * The landing opens the target's enclosing route frames and marks those
   * routes PLAYED, exactly as if each had been picked, so a forward press
   * carries on inside the route and the route rows' seen marks agree. Skip
   * ends, any open choice is left, the landing's routes become the last
   * picks at their decisions, and it arrives unsettled as a forward read
   * (its media plays). The played-this-pass record keeps only the
   * decisions before the target, as a chapter jump's does (`enterAt`), so
   * reading on plays the later decisions' routes afresh. A no-op when
   * there is nowhere to go.
   */
  jumpToUnseen(): void;
  /**
   * Whether unseen content the reader passed over lies BEFORE the cursor
   * (the resume notice, docs/plan.md Phase 18): an item `jumpToUnseen()`
   * could reach, earlier in the array, and not inside a route the reader
   * declined (an unplayed route of a decision with another route played —
   * the end card counts those).
   */
  hasEarlierUnseen(): boolean;
  /**
   * Bookmark click (a card on the branch map; docs/player.md, "Bookmarks"): move the cursor to
   * `index`, clamped to `[0, highest index ever shown]`. Nothing unseen is
   * entered — unseen items are reached by `advance()` or `choose()` — and no
   * decision fires; the route stack is left as it is. Inert while a choice
   * is open. The arrival is
   * UNSETTLED, unlike a resume landing: a bookmark click "continues the
   * novel from that time point", so the item's text hold replays and
   * auto-advance carries the reader onward.
   */
  goTo(index: number): void;
  /**
   * Branch map click on a decision (docs/plan.md Phase 31): show decision
   * `decision`'s choice screen (a position in the resolved table) exactly
   * as a wheel step onto it would — its enclosing route frames, the walk's
   * route highlighted (the last pick there, else the longest seen route),
   * the current seen marks and return-row rule, the played-this-pass
   * record as of the screen. Nothing is marked seen or played and nothing
   * is answered; a pick from it is a real `choose()`. Inert unless the
   * reader reached the decision: its `after` item seen, a route of it
   * entered (a chapter jump lands inside routes whose `after` is unread),
   * or a decision nested in it reached (render/mapmodel.ts `markMap`
   * draws the same rule).
   */
  showChoice(decision: number): void;
  /**
   * Decision overlay: pick route `routeIdx` (the index in
   * `MachineState.choice.routes`, so 1..9 minus one, or a pointer click).
   * The route is marked played, its frame is pushed for nesting, and its
   * first item is entered as a forward entry — shown, marked seen, its own
   * timing armed; it becomes the decision's last pick. From a choice screen
   * the wheel walked to this is the same real pick. Inert when no choice is
   * open or the index is out of range. Skip armed on the choice
   * (`toggleSkip()`) starts on the route's first item, or turns off when it
   * has nothing seen to run through; auto-forward, if on, arms that item's
   * hold as for any arrival. `source` `"map"` marks a branch-map route
   * click (render/mapmodel.ts `runJump`): the same pick, arriving as a
   * `jump` (`Machine.arrival`) where a pick on the choice screen is `read`.
   * `picks`, with a route of a test clicked there: the routes of earlier
   * choices it is read with, which the reader is on from here (docs/plan.md
   * Phase 69 item 3).
   */
  choose(routeIdx: number, source?: "map", picks?: readonly PickChange[]): void;
  /**
   * Branch map click on a shared span's box (docs/plan.md Phase 60 item
   * 9h): enter shared span `span` (its place in the decision's `shared`)
   * of decision `decision` at its first item, as `jumpToUnseen()` enters
   * its target: the open frames become the item's enclosing route frames
   * with the route leading in innermost (the reader's last pick that
   * leads there, else a played one, else the first; docs/content-format.md,
   * "Branches"), each of those routes marked played and made its
   * decision's last pick, so reading on carries on through the span and
   * its `result` acts at its end; the played-this-pass record keeps only
   * the decisions before the span, as a chapter jump's does (`enterAt`).
   * Skip ends, any open choice is left, and
   * the item arrives as a `jump` (`Machine.arrival`), shown as a forward
   * read. Inert unless the reader reached the decision (as for
   * `showChoice`), or for a span that does not resolve.
   */
  enterSpan(decision: number, span: number): void;
  /**
   * Branch map click on a chapter's heading (docs/content-format.md,
   * "Chapters"; docs/plan.md Phase 63 item 1): enter item `index`, seen or
   * not, as `jumpToUnseen()` enters its target: the open frames become the
   * item's enclosing route frames (a shared span's led into by the reader's
   * last pick that leads there, else a played one, else the first), each
   * of those routes marked played and made its decision's last pick, so
   * Space reads on inside them. The played-this-pass record keeps only the
   * decisions before the item (as a bookmark taken there would hold it), so
   * reading on plays the later decisions' routes afresh. Skip ends, any
   * open choice is left, and the item arrives as a `jump`: a seen one as
   * a navigation (`nav`), an unseen one as a forward read (`advance`, its
   * media plays). The caller decides whether the reader may go there.
   */
  enterAt(index: number): void;
  /**
   * "Return to main route" on a decision whose CONTINUING route has
   * completed: proceed to the decision's `continueAt`. Inert unless the open
   * choice offers it (`MachineState.choice.continueOption`, which requires a
   * completed continuing route — docs/plan.md Phase 18), and it does not
   * mark the continuing route played — its items are skipped, not replayed.
   * An answer like `choose()`: armed skip starts on the item it lands on.
   */
  chooseContinue(): void;
  /**
   * Pass-complete report for the current video item: the file's `ended`, or
   * a report at `endSeconds` when a playback range bounds it. It increments
   * the item's ended count, which must reach `loopCount` — alongside the
   * time bound — before a standalone video completes. Ignored when the item has
   * `holdSeconds` (a background video loops freely and never gates), while a
   * `text` item follows, during skip mode, and once the item is settled.
   * Below the seen edge a navigation arrival shows a still that reports
   * nothing, so the ended half of the gate drops out there and the item
   * completes on its time bound alone (docs/plan.md Phase 16, "Auto-forward
   * stall at part-012"); an advance below that edge does play and does report,
   * and the same bound paces its replay.
   */
  mediaEnded(): void;
  /**
   * The stage's video clock (docs/plan.md Phase 49, "Video segments"): a
   * source the visual layer sets once it exists, returning the current
   * media time, in seconds, of the stage's video while the stage plays
   * the video of the item on show (a video a menu holds paused counts as
   * playing), and null while it shows a still (a `nav` arrival below the
   * seen edge, skip) or no video. Null or never set means no video plays.
   * `advance()` reads it on the last item of a video's chain whose item
   * has `segments`: a Space press there steps to the next segment
   * (`MachineState.segment`) instead of leaving while the stage plays the
   * video. Setting it changes no state.
   */
  setVideoClock(clock: (() => number | null) | null): void;
  /**
   * What the stage tells a skip burst (docs/plan.md Phase 69 item 4), set by
   * the visual layer once it exists; null or never set, a burst paces by the
   * dwell alone. A burst whose dwell is over waits while the picture under
   * the cursor is still `coming`, at most `SKIP_PICTURE_WAIT_MS` from its
   * arrival, and passes a `blank` item in no time. Changes no state.
   */
  setSkipStage(stage: SkipStage | null): void;
  /**
   * The picture under the cursor of a skip burst went in at `at`
   * (`Date.now()`) and has been painted, or proved blank: its dwell counts
   * from there, some of it at least still to come. Nothing outside a
   * burst.
   */
  skipPainted(at: number): void;
  /**
   * Settings on the Esc screen (docs/plan.md Phase 9; `c` is retired):
   * replace the pacing settings with a full snapshot; the machine copies
   * it and never reads storage.
   * Changes apply live, each where its setting takes effect:
   *
   * - `readingSpeed` (and `skipDwellMs`): a pending auto-advance is
   *   re-armed as if the new settings had held since the item began, so
   *   the time already shown counts toward the new total — a 2400 ms hold
   *   changed to a 1200 ms one at 500 ms fires 700 ms later. A new total
   *   already behind the elapsed time fires on the next tick. An item
   *   with no pending timer (manual mode, an open choice, a completed item
   *   with nothing after it, or one waiting on a video's `ended`) is not
   *   armed by this call. A pending `minPlaySeconds` chain-exit floor
   *   re-arms from the chain's own start instant, so the time already
   *   shown counts toward the floor exactly as toward the hold (Phase 15).
   * - `skipAll`: read when skip mode meets content the reader has not seen,
   *   so a change takes effect at the next crossing into unseen content.
   * - `skipPlaysVideos`: a pending skip timer on a video re-times as for
   *   `readingSpeed` (dwell <-> the video's bound), and the state's
   *   `skipVideo` flag follows at once.
   * - `playAllRoutes`: read when a decision fires, so a change takes effect
   *   at the next decision; a choice already open stays open (the reader
   *   answers it, or turns the setting off and back on to auto-play it).
   *
   * After `destroy()` it is inert, like every other command.
   */
  setSettings(settings: MachineSettings): void;
  /**
   * Whether the reader hears voice lines (docs/plan.md Phase 47, item 5;
   * docs/content-format.md "Timing"): sound on, Voice above 0 and sound
   * unlocked, as the audio module (render/audio.ts) finds. While true, an
   * item's auto-forward hold lasts at least as long as its voice line, the
   * track's `durationSeconds` less its `startSeconds`; skip, manual mode
   * and a manifest without that track are untouched. False at
   * construction. A change re-times a pending hold as `setSettings` does,
   * from when the item's timer was armed.
   */
  setVoiceAudible(audible: boolean): void;
  /**
   * A new language shown (docs/plan.md Phase 56 item 3): the words the
   * holds and choice screens read (`MachineOptions.words`; null for the
   * manifest's own). The state is emitted again, so an open choice redraws
   * its prompt and labels, and a pending hold re-times as `setSettings`
   * does, from when the item's timer was armed. Nothing else moves: the
   * position, picks, seen set and auto-forward stay.
   */
  setWords(words: MachineWords | null): void;
  /**
   * A spoken line's hold (docs/plan.md Phase 52; render/spoken.ts): while
   * the reader hears voice lines (`setVoiceAudible`), the auto-forward hold
   * of item `index` lasts at least until `untilMs`, a `Date.now()` time:
   * 20 s from arrival while its line is generated, then the line's own end
   * once it plays. Null clears it. A hold for an item other than the one
   * under the cursor counts for nothing; skip and manual mode are
   * untouched, as for a recorded voice. A change re-times a pending hold.
   */
  setSpokenHold(index: number, untilMs: number | null): void;
  /**
   * `a`: the auto-forward toggle (docs/plan.md Phase 13b, docs/player.md,
   * "Auto-forward"). Manual (off) is the player's start (main.ts constructs with
   * `autoAdvance: false`): nothing arms a hold timer, so items wait for
   * `advance()`, the wheel, or skip mode. Turning auto on arms what is
   * left of the current item's hold, measured from when the item first
   * appeared, so an item already up past its hold moves on at the next
   * tick. A settled item counts too (docs/plan.md Phase 43): a resume
   * landing, or the item Space stopped a skip burst on, moves on like any
   * other. Nothing arms while a choice is open (it waits for its answer —
   * turned on there, it runs from the first item the answer shows, whose
   * hold arms as for any arrival (docs/plan.md Phase 43); play-all's
   * auto-pick runs on its own timer) or on a settled item with
   * nothing after it (the last item, or a route's last item once its menu
   * has closed). Turning auto off cancels the pending hold. Skip mode is
   * unaffected either way — its dwell is the reader's own command and runs
   * in both modes.
   */
  setAutoAdvance(on: boolean): void;
  isAutoAdvance(): boolean;
  /**
   * Reports every real flip of the auto-forward mode (docs/plan.md Phase
   * 20): `a` either way, and the Space that stops auto (alone or ending a
   * skip burst). A repeat of the current mode reports nothing, and so do
   * construction (a load or resume), Tab, pause/resume, a choice and the
   * end — none of them changes the mode. Not a state change: subscribers
   * see nothing. Returns the unsubscribe; destroy() drops every listener.
   */
  onAutoAdvanceChange(listener: (on: boolean) => void): () => void;
  /**
   * Reports every real flip of skip mode (docs/plan.md Phase 43), the
   * twin of `onAutoAdvanceChange`: on when Tab starts a burst or arms one
   * on an open choice; off whenever neither is left — Tab again, Space, the
   * burst stopping (the last seen item, a choice, the end), the wheel, `e`,
   * `u`, a map click or a restore ending it, an armed answer with nothing
   * seen to run through, Space taking a play-all auto-pick. Each is
   * reported after the state change that makes it, once (the subscribers
   * have seen that state). A play-all choice a burst carries on through
   * reports nothing, nor do a Tab that does nothing (nothing seen ahead,
   * or where the story ends),
   * construction, pause/resume or a repeat. A shared span's own burst
   * (`MachineState.readAgain`) is reported on as it starts, and not off
   * when it ends with the span (Space stopping it first reports it, as
   * for Tab's). When Space stops a burst in
   * auto-forward the skip flip is reported before the auto-forward one.
   * Not a state change itself; returns the unsubscribe; destroy() drops
   * every listener.
   */
  onSkipChange(listener: (on: boolean) => void): () => void;
  /**
   * The key help's machine freeze (docs/plan.md Phase 13b): cancels the
   * pending timer — hold or skip dwell — and arms none while paused, so
   * the machine waits with no timers while the help screen is up.
   */
  pause(): void;
  /**
   * Ends `pause()`: the current item's hold re-arms FRESH (a skip dwell
   * too), like the other paused overlays — the wait restarts from the
   * moment of closing. In auto-forward that holds for a settled item too
   * (docs/plan.md Phase 43), with `setAutoAdvance`'s exceptions: an open
   * choice waits for its answer (a play-all countdown restarts its own
   * phase instead), and a settled item with nothing after it stays. In
   * manual mode a settled item still waits for the reader's press.
   */
  resume(): void;
  /** Cancels the pending timer and drops all subscribers. */
  destroy(): void;
}

export const defaultScheduler: Scheduler = {
  schedule: (callback, delayMs) => globalThis.setTimeout(callback, delayMs),
  cancel: (handle) => globalThis.clearTimeout(handle as never),
};

/**
 * Text hold in ms: max(minHold, codepoints(text) * msPerChar * factor /
 * speed), where `factor` is the reading-time factor of the language the
 * text is shown in (docs/content-format.md "Timing"; 1 for most) and the
 * code points are those shown, its text tags read (`shownLength`).
 */
export function textHoldMs(
  text: string | undefined,
  settings: MachineSettings,
  factor = 1,
): number {
  return lengthHoldMs(shownLength(text ?? ""), settings, factor);
}

/**
 * The text hold of `chars` shown code points (`textHoldMs`): what a part
 * of a line holds for, its `heldLength` (docs/content-format.md, "Timing").
 */
export function lengthHoldMs(
  chars: number,
  settings: MachineSettings,
  factor = 1,
): number {
  if (chars === 0) return settings.minHoldMs;
  return Math.max(
    settings.minHoldMs,
    (chars * settings.msPerChar * factor) / settings.readingSpeed,
  );
}

/** Effective `loopCount` of a video item, default 1. */
function videoLoops(item: VideoItem): number {
  return item.loopCount ?? 1;
}

/**
 * Length of a video item's playback range, in seconds
 * (docs/content-format.md, "Video playback ranges"): `startSeconds` defaults
 * to 0 and `endSeconds` to the file's total `durationSeconds`, so a video
 * without a range spans the whole file. Raw float math — nothing rounds.
 */
function videoRangeSeconds(item: VideoItem): number {
  const start = item.startSeconds ?? 0;
  const end = item.endSeconds ?? item.durationSeconds;
  return end - start;
}

/**
 * Length of a video item's loop pass, in seconds (docs/content-format.md,
 * "Video playback ranges"): `loopStartSeconds` to the range end, where
 * `loopStartSeconds` defaults to `startSeconds` — so without it the loop pass
 * equals the first pass. Raw float math — nothing rounds.
 */
function videoLoopPassSeconds(item: VideoItem): number {
  const end = item.endSeconds ?? item.durationSeconds;
  const loopStart = item.loopStartSeconds ?? item.startSeconds ?? 0;
  return end - loopStart;
}

/**
 * A standalone video's media-gate time bound, in ms: `holdSeconds` when
 * present — the video is then background and only the clock gates — else the
 * passes summed: the first pass (`videoRangeSeconds`) plus `loopCount - 1`
 * loop passes, which restart at `loopStartSeconds` and are the range again
 * without it (docs/content-format.md, "Timing"). Equal to the range length ×
 * `loopCount` when `loopStartSeconds` is absent. The pass-complete half of the
 * gate is unchanged: the machine counts `mediaEnded()` reports however the
 * renderer emits them (per range end via rVFC, or the file's `ended` without a
 * range). Raw float math — no rounding.
 */
function videoGateMs(item: VideoItem): number {
  if (item.holdSeconds !== undefined) return item.holdSeconds * 1000;
  const firstPassMs = videoRangeSeconds(item) * 1000;
  const loopPassMs = videoLoopPassSeconds(item) * 1000;
  return firstPassMs + (videoLoops(item) - 1) * loopPassMs;
}

/**
 * An animation's `frameSeconds` when they fit its frames, one finite number
 * above 0 per frame (docs/content-format.md, "Items"), else null: even
 * timing at `fps`. A folder the validator refuses plays at `fps`.
 */
export function animationFrameSeconds(
  item: Pick<AnimationItem, "frames" | "frameSeconds">,
): readonly number[] | null {
  const seconds = item.frameSeconds;
  if (!Array.isArray(seconds) || seconds.length !== item.frames.length) {
    return null;
  }
  return seconds.every(
    (s) => typeof s === "number" && Number.isFinite(s) && s > 0,
  )
    ? seconds
    : null;
}

/**
 * One loop of an animation, in ms (docs/content-format.md, "Timing"): the
 * sum of its `frameSeconds`, else `len(frames) / fps`.
 */
export function animationLoopMs(
  item: Pick<AnimationItem, "frames" | "fps" | "frameSeconds">,
): number {
  const seconds = animationFrameSeconds(item);
  if (seconds === null) return (item.frames.length * 1000) / item.fps;
  return seconds.reduce((sum, s) => sum + s * 1000, 0);
}

/**
 * The frame an animation shows as a still (rewind, skip, a `nav` arrival
 * below the seen edge): `frames[0]` on its own item, and on a `text` item
 * after it the last frame when it holds that (`holdLastFrame`,
 * docs/content-format.md "Text items"), else `frames[0]` too.
 */
export function animationStillFrame(
  item: Pick<AnimationItem, "frames" | "holdLastFrame">,
  onText: boolean,
): string {
  return onText && item.holdLastFrame === true
    ? item.frames[item.frames.length - 1]
    : item.frames[0];
}

/**
 * The picture a video shows as a still (rewind, skip, a `nav` arrival below
 * the seen edge, a bookmark's thumbnail): its `poster` on its own item, and
 * on a `text` item after it its `lastFrame` when it holds that
 * (`holdLastFrame`, docs/content-format.md "Text items"), else the poster
 * too, as it is when a held video has no `lastFrame` (a folder the
 * validator refuses).
 */
export function videoStillFrame(
  item: Pick<VideoItem, "poster" | "lastFrame" | "holdLastFrame">,
  onText: boolean,
): string {
  return onText && item.holdLastFrame === true && item.lastFrame !== undefined
    ? item.lastFrame
    : item.poster;
}

/**
 * Auto-advance delay for an item, in ms: the time the item must be on screen
 * before it may complete. `nextIsText` marks a media item whose following
 * item is `text`: the chain advances on text holds alone, so an animation's
 * loop time and a video's gate drop out. A standalone video's true advance
 * also waits for its `mediaEnded()` loops unless the chain applies, so the
 * ended count is a second condition the machine checks when this elapses.
 * `timeScale` (test only, `MachineOptions.timeScale`) multiplies the text
 * hold alone.
 */
export function itemHoldMs(
  item: Item,
  settings: MachineSettings,
  nextIsText = false,
  shown?: {
    readonly text: string | undefined;
    readonly factor: number;
    /** The code points held, a line's last part's (`heldLength`). */
    readonly length?: number;
  },
  timeScale = 1,
): number {
  // The text as drawn, in its language (`MachineWords.itemText`), else
  // the manifest's; a test's `timeScale` shortens it, never the media.
  const hold =
    timeScale *
    (shown === undefined
      ? textHoldMs(item.text, settings)
      : shown.length !== undefined
        ? lengthHoldMs(shown.length, settings, shown.factor)
        : textHoldMs(shown.text, settings, shown.factor));
  if (nextIsText) return hold;
  if (item.type === "animation") {
    return Math.max(hold, animationLoopMs(item) * item.loopCount);
  }
  if (item.type === "video") return Math.max(hold, videoGateMs(item));
  return hold;
}

/**
 * How long a timed item shows before it moves on by itself, in ms
 * (`moveOn`, docs/content-format.md "Timing"), or null for an item that
 * waits like any other: its `moveOn` seconds, or with `"media"` an
 * animation's loops (`animationLoopMs` times `loopCount`) or a video's
 * gate (`videoGateMs`: `holdSeconds`, else its counted passes). An item
 * with a non-empty `text`, a `"media"` on an image or a line, and a value
 * that is not a finite number at least 0 are not timed: the validator
 * refuses them, and the player waits there as an older one does.
 */
export function moveOnMs(item: Item | undefined): number | null {
  const moveOn = item?.moveOn;
  if (item === undefined || moveOn === undefined) return null;
  if (typeof item.text === "string" && item.text.trim() !== "") return null;
  if (moveOn === "media") {
    if (item.type === "animation")
      return animationLoopMs(item) * item.loopCount;
    if (item.type === "video") return videoGateMs(item);
    return null;
  }
  return typeof moveOn === "number" && Number.isFinite(moveOn) && moveOn >= 0
    ? moveOn * 1000
    : null;
}

/**
 * How long a skip burst waits for a picture to be loaded, decoded and
 * painted (`Machine.setSkipStage`), from its arrival: the pictures ahead are
 * decoded as a burst runs, so one that takes longer has stalled, and the
 * burst goes on without it, the picture before it still on screen.
 */
export const SKIP_PICTURE_WAIT_MS = 1000;

/**
 * What a skip burst leaves a picture at least once it has been painted: half
 * a frame at 60 Hz. A large one can take its whole dwell to paint, and the
 * next, drawn at once, would replace it before a screen showed it.
 */
const SKIP_PAINTED_MS = 8;

/** What the stage tells a skip burst (`Machine.setSkipStage`). */
export interface SkipStage {
  /** The picture under the cursor is not painted yet. */
  coming(): boolean;
  /**
   * Item `index` is known to show nothing, its picture all black and no line
   * over it (render/skipstill.ts `mayPass`).
   */
  blank(index: number): boolean;
}

/** Whether `item` moves on by itself (`moveOnMs` is not null). */
export function isTimed(item: Item | undefined): boolean {
  return moveOnMs(item) !== null;
}

/**
 * Whether item `index` is a picture a `text` item may show: a media item
 * that carries on (docs/content-format.md, "Text items"; `carries: false`
 * says it does not, docs/plan.md Phase 61 item 2).
 */
export function carriesOn(items: readonly Item[], index: number): boolean {
  const item = items[index];
  return item !== undefined && item.type !== "text" && item.carries !== false;
}

/**
 * Index of the item whose visual item `index` shows IN ARRAY ORDER: a media
 * item its own; a `text` item the nearest earlier media-bearing item's that
 * carries on (`carriesOn`), else, with none before it, the nearest earlier
 * media item's, flagged or not (docs/content-format.md, "Text items").
 * That is the rule without decisions, and an older player's everywhere
 * (which knows no flag); a player follows the reader's path instead
 * (`Machine.visualIndexAt`). A `text` item before any media item is a
 * schema violation; index 0 is returned then, so the result is always a
 * usable index for a non-empty manifest.
 */
export function visualIndexFor(items: readonly Item[], index: number): number {
  if (items[index]?.type !== "text") return index;
  let media = -1;
  for (let i = index - 1; i >= 0; i -= 1) {
    if (items[i].type === "text") continue;
    if (carriesOn(items, i)) return i;
    if (media < 0) media = i;
  }
  return Math.max(media, 0);
}

/**
 * Whether `item` is a text item with a `layers` array (docs/content-format
 * .md, "Sprites over the reader's picture"), an empty one included: from
 * it on, until a picture item, the line's picture is drawn with them.
 */
export function hasOverLayers(item: Item | undefined): boolean {
  return item?.type === "text" && Array.isArray(item.layers);
}

/**
 * The text item whose `layers` item `index` shows over its picture IN
 * ARRAY ORDER (`Machine.layersIndexAt` without decisions): walking back
 * from `index`, the first text item with `layers` met before any picture
 * item; -1 when a picture item (one that does not carry on included) or
 * the start comes first, and for a picture item `index`.
 */
export function layersIndexFor(items: readonly Item[], index: number): number {
  if (items[index]?.type !== "text") return -1;
  for (let i = index; i >= 0; i -= 1) {
    if (items[i].type !== "text") return -1;
    if (hasOverLayers(items[i])) return i;
  }
  return -1;
}

/** A route with its item references resolved to indices. */
export interface ResolvedRoute {
  id: string;
  label: string;
  startIndex: number;
  endIndex: number;
  result: RouteResult;
  /** True for the decision's `continuingRoute`, whose `result` is moot. */
  continuing: boolean;
  /**
   * The picture on its choice row (`Route.picture`), as the manifest names
   * it; the renderer checks and resolves it.
   */
  picture?: string;
  /**
   * The shared span this route's `then` names (docs/content-format.md,
   * "Branches"), read after its end in place of acting on its `result`:
   * a span of its own decision or of one enclosing it. Absent without a
   * `then` that resolves (`resolveThens`).
   */
  then?: SpanRef;
  /**
   * The decision its `returnTo` names (since 1.18.0; docs/content-format.md,
   * "Branches"), by its index: one enclosing this route's decision, whose
   * choice screen the route's end offers again. Absent unless it resolves
   * (`resolveReturns`).
   */
  returnTo?: number;
  /**
   * True on a route with a `returnTo` that resolves and `filler: true`
   * (since 1.19.0): Play all routes never picks it, `u` and the end card
   * leave it alone. A route going back without it is content: Play all
   * routes takes it once a pass, first at its decision (`nextAutoRoute`).
   */
  filler?: boolean;
}

/** A shared span by its decision and its place in that decision's `shared`. */
export interface SpanRef {
  readonly decision: number;
  readonly span: number;
}

/** A decision's `shared` span with its item references resolved to indices. */
export interface ResolvedSpan {
  id: string;
  startIndex: number;
  endIndex: number;
  result: RouteResult;
  /**
   * The shared span its own `then` names (since 1.16.0): read after its
   * end in place of acting on its `result`. Absent without a `then` that
   * resolves (`resolveThens`).
   */
  then?: SpanRef;
  /**
   * A between-only span (since 1.18.0; `SharedSpan.between`): a route of
   * its own decision goes on into it only while another route of the
   * decision is unplayed this pass (`skipsBetween`), and each entry reads
   * it, never a skip as read already. False unless it is a `shared` span
   * with no `then` of a pure choice.
   */
  between: boolean;
}

/**
 * Whether a route's end leads on to its decision's `continueAt` in story
 * order: the continuing route, or a `"continue"` one (docs/content-format.md,
 * "Branches"). `resolveDecisions` keeps a `"continue"` route only on a
 * decision that has a `continueAt`. The timeline and the branch map draw
 * this; the flow off a `"continue"` route's end also asks play-all.
 */
export function joinsAtContinue(route: ResolvedRoute): boolean {
  return route.continuing || route.result === "continue";
}

/** A decision with its item references resolved to indices. */
export interface ResolvedDecision {
  /** Position in the resolved table: what the stack and context store. */
  index: number;
  id: string;
  prompt: string;
  afterIndex: number;
  routes: ResolvedRoute[];
  /**
   * Its `shared` spans that resolve, then its `sharedHolding` ones
   * (docs/content-format.md, "Branches"): both ends name items, in
   * order, and a `"continue"` one has a join.
   */
  shared: ResolvedSpan[];
  /** Index into `routes` of the continuing route; -1 without one. */
  continuingRoute: number;
  /** Item index the continuing route proceeds to; -1 without one. */
  continueAt: number;
  /**
   * The decision enclosing this one: the one whose narrowest route span or
   * shared span holds its `after` item; -1 at the top level.
   */
  parent: number;
  /**
   * The place in the parent's `shared` of the span holding this decision
   * (since 1.16.0, docs/content-format.md "Branches"), -1 when a route of
   * it does (or at the top level).
   */
  holderSpan: number;
  /**
   * The decision this one follows (`follows`, docs/content-format.md,
   * "Branches"), -1 for none: a table the validator would reject leaves
   * an ordinary decision, as an older player reads every one.
   */
  follows: number;
  /**
   * With `follows`: for each route of the followed decision, by position,
   * what this one takes there (`Take`): the route whose `when` names it
   * (else the `when`-less route), -1 where none does and the decision
   * passes on to `continueAt`, or a nested decision whose own picks decide
   * (a `when` path). Empty without `follows`.
   */
  takes: Take[];
}

/**
 * What a following decision takes at one outcome of the decision it
 * follows: a route index (-1 none: it passes on to `continueAt`), or,
 * where `when` paths name routes of a decision nested in that outcome's
 * route, that decision and what it takes at each of its routes.
 */
export type Take = number | { decision: number; takes: Take[] };

/** Whether some outcome of `takes`, at any depth, takes no route. */
function takesPass(takes: readonly Take[]): boolean {
  return takes.some((take) =>
    typeof take === "number" ? take < 0 : takesPass(take.takes),
  );
}

/** One open decision context: the route of it the reader is inside. */
interface Frame {
  decision: number;
  route: number;
}

/**
 * What an item is read inside (`holderAt`): a route, by its frame, or a
 * shared span.
 */
export type Holder = { readonly frame: Frame } | { readonly ref: SpanRef };

/**
 * Where the story goes from item `index`, `holder` the narrowest route or
 * shared span holding it: `"ends"` on an ENDING item, the last of a route or
 * span whose `result` is `"ending"`. Where several end on one item the
 * innermost decides, as it does for the step off it (docs/plan.md Phase 69
 * item 8c): one with `then` goes on into its span (`"shared"`), a
 * `"return"` one and one with `returnTo` go back to a choice, a between-only
 * span's end offers its choice again (`"returns"`), and one that joins
 * inside what holds its decision (`around`) reads on (`"continues"`); one
 * that joins past that ends it too, so what holds it decides. Null where
 * nothing holds the item, or the last to end there. The end card
 * (`isEnding`) and the branch map's end marks (render/mapmodel.ts) read it.
 */
export function endOutcome(
  decisions: readonly ResolvedDecision[],
  index: number,
  holder: Holder | null,
  around: (decision: ResolvedDecision) => Holder | null,
): "ends" | "returns" | "shared" | "continues" | null {
  for (let depth = 0; depth <= 2 * decisions.length; depth += 1) {
    if (holder === null) return null;
    const { decision: at } = "ref" in holder ? holder.ref : holder.frame;
    const decision = decisions[at];
    const end: ResolvedRoute | ResolvedSpan =
      "ref" in holder
        ? decision.shared[holder.ref.span]
        : decision.routes[holder.frame.route];
    if ("between" in end && end.between) return "returns";
    if (end.endIndex !== index) return "continues";
    if (end.then !== undefined) return "shared";
    if (end.result !== "continue" && !("continuing" in end && end.continuing))
      return end.result === "return" ? "returns" : "ends";
    if (
      decision.parent < 0 ||
      decision.continueAt <= holderEndOf(decisions, decision)
    )
      return "continues";
    holder = around(decision);
  }
  return "continues";
}

/**
 * The last item of the route or shared span holding a nested decision,
 * -1 for a top-level one.
 */
function holderEndOf(
  decisions: readonly ResolvedDecision[],
  { parent, holderSpan, afterIndex }: ResolvedDecision,
): number {
  if (parent < 0) return -1;
  const { routes, shared } = decisions[parent];
  if (holderSpan >= 0) return shared[holderSpan].endIndex;
  const route = routes.find(
    (r) => afterIndex >= r.startIndex && afterIndex <= r.endIndex,
  );
  return route === undefined ? -1 : route.endIndex;
}

/**
 * A decision's menu-region end: the max `end` over all of its routes and
 * its shared spans (a pure choice's close continues past both).
 */
function regionEnd(decision: ResolvedDecision): number {
  let end = -1;
  for (const route of decision.routes) {
    if (route.endIndex > end) end = route.endIndex;
  }
  for (const span of decision.shared) {
    if (span.endIndex > end) end = span.endIndex;
  }
  return end;
}

/**
 * How many jumps of whole routes the wheel goes back across; before those
 * it goes in story order. It bounds a save.
 */
const JUMPS_KEPT = 100;

/** The decision the overlay is showing, and whether it offers a return. */
/** Where one step of the story came to while nothing is shown (`walkOn`). */
type Landing =
  | { kind: "item"; index: number; flow: Flow }
  /** A choice opening: what `openChoice` was asked. */
  | {
      kind: "choice";
      decision: number;
      via: number;
      auto: boolean;
      back: Frame | null;
      over: number | undefined;
    }
  /**
   * A route that reads on no further, of a decision followed whole: an
   * ending or returning one, or by its span (`via`, `viaEnd`), or one going
   * back to an enclosing decision.
   */
  | { kind: "stop"; frame: Frame; via: number; returnTo?: number }
  /** Past the last item. */
  | { kind: "end" };

/** What a forward step of a story read by whole routes comes to (`walkOn`). */
type Outcome =
  | {
      kind: "item";
      index: number;
      flow: Flow;
      /** Set when it is not the story's own next step. */
      jump: JumpView | null;
      /** The first item not read yet: `index`, or the one after it. */
      ahead: number;
    }
  | (Landing & { kind: "choice" })
  | { kind: "over" };

/** A route on the way to an item: one that holds it, or `led` to its scene. */
interface Way {
  readonly frame: Frame;
  readonly led: boolean;
}

/** The state a silent step may change (`checkpoint`, `rollback`). */
interface Checkpoint {
  undo: number;
  cursor: number;
  stack: readonly Frame[];
  strays: ReadonlySet<string>;
  passBase: readonly RouteSet[] | null;
  following: FollowRecord;
  reads: ReturnType<typeof createReadRuns>;
  jumpsBehind: number;
  skipping: boolean;
  skipArmed: boolean;
  spanSkip: boolean;
  spanSkipArm: boolean;
  skipReported: boolean;
}

interface PendingChoice {
  decision: number;
  continueOption: boolean;
  /**
   * The route whose end re-offered it, or -1 on a first fire; past the
   * routes' indices, the shared span whose end did (`viaEnd`).
   */
  via: number;
  /**
   * Present on a screen the wheel walked onto: the route the walk takes
   * from it (`ChoiceView.walkRoute`; -1 past a pure choice's region).
   */
  walk?: number;
  /**
   * The item the choice stands at in the walk where it is not the end
   * `via` names (or, for -1, the `after` item), which is the item drawn
   * under it unless `drawnOf` says otherwise: on a re-offer from the end of an enclosing
   * decision's shared span (`spanReturn`, `via` -1), that span's last
   * item; on one reached from a nested end whose join or close passed the
   * end of the route or span `via` names (Phase 61 item 13d), and on a
   * walked screen standing over such an end (`forwardOf`), that end.
   */
  over?: number;
}

/**
 * Resolves the branch table to item indices (docs/content-format.md,
 * "Branches"). The validator has already checked the table; an unresolvable
 * item id, an inverted span, a continuing route without `continueAt` or a
 * `"continue"` route on a decision without one (no join to continue to)
 * drops that one decision rather than guessing, so the manifest still plays.
 */
export function resolveDecisions(
  items: readonly Item[],
  branches: readonly Branch[],
): ResolvedDecision[] {
  const resolved: ResolvedDecision[] = [];
  /** The `branches` entry of each resolved decision, by position. */
  const sources: Branch[] = [];
  if (items.length === 0 || branches.length === 0) return resolved;
  const byId = new Map<string, number>();
  items.forEach((item, index) => {
    if (!byId.has(item.id)) byId.set(item.id, index);
  });
  for (const branch of branches) {
    const afterIndex = byId.get(branch.after);
    if (afterIndex === undefined) continue;
    const continuingRoute = branch.routes.findIndex(
      (route) => route.id === branch.continuingRoute,
    );
    const continueAt =
      branch.continueAt === undefined
        ? -1
        : (byId.get(branch.continueAt) ?? -1);
    // `continuingRoute` and `continueAt` are a pair; a half of the pair that
    // does not resolve leaves the join unknown, so the decision is dropped.
    if (continuingRoute >= 0 !== continueAt >= 0) continue;
    const routes: ResolvedRoute[] = [];
    let sound = branch.routes.length >= 2;
    branch.routes.forEach((route, index) => {
      const startIndex = byId.get(route.start);
      const endIndex = byId.get(route.end);
      if (startIndex === undefined || endIndex === undefined) {
        sound = false;
        return;
      }
      if (startIndex > endIndex) sound = false;
      if (route.result === "continue" && continueAt < 0) sound = false;
      routes.push({
        id: route.id,
        label: route.label,
        startIndex,
        endIndex,
        result: route.result ?? "ending",
        continuing: index === continuingRoute,
        ...(typeof route.picture === "string"
          ? { picture: route.picture }
          : {}),
      });
    });
    if (!sound || routes.length !== branch.routes.length) continue;
    resolved.push({
      index: resolved.length,
      id: branch.id,
      prompt: branch.prompt,
      afterIndex,
      routes,
      shared: resolveShared(branch, byId, continueAt),
      continuingRoute,
      continueAt,
      parent: -1,
      holderSpan: -1,
      follows: -1,
      takes: [],
    });
    sources.push(branch);
  }
  const kept = keepInsideSpans(resolved, sources);
  resolveFollows(kept.decisions, kept.sources);
  resolveThens(kept.decisions, kept.sources);
  resolveReturns(kept.decisions, kept.sources);
  return kept.decisions;
}

/**
 * Sets each route's `returnTo` (docs/content-format.md, "Branches";
 * folder_model.py `_resolve_returns`): the decision of that id enclosing
 * the route's decision (up the `parent` chain, through routes and spans),
 * where the route is not the continuing one, has no `then` that resolves
 * and its `result` is `"return"`, and its decision keeps a route without
 * one. Any other reads as absent, as a player older than 1.18.0 reads
 * every one: the route's own `"return"` acts. A resolved one keeps its
 * `filler` mark (since 1.19.0).
 */
function resolveReturns(
  resolved: ResolvedDecision[],
  sources: readonly Branch[],
): void {
  resolved.forEach((decision, position) => {
    const found: (number | undefined)[] = sources[position].routes.map(
      (route, routeIdx) => {
        const name = route.returnTo;
        const own = decision.routes[routeIdx];
        if (typeof name !== "string" || own === undefined) return undefined;
        if (own.continuing || own.then !== undefined) return undefined;
        if (own.result !== "return") return undefined;
        for (
          let at = decision.parent, depth = 0;
          at >= 0 && depth < resolved.length;
          at = resolved[at].parent, depth += 1
        )
          if (resolved[at].id === name) return at;
        return undefined;
      },
    );
    if (found.every((at) => at !== undefined)) return;
    found.forEach((at, routeIdx) => {
      if (at === undefined) return;
      decision.routes[routeIdx].returnTo = at;
      if (sources[position].routes[routeIdx].filler === true)
        decision.routes[routeIdx].filler = true;
    });
  });
}

/**
 * By decision, the narrowest route span (or, with `spans`, route or shared
 * span) of another decision holding its `after` item: that decision and the
 * span's place in its `shared` (-1 for a route); the earliest decision on a
 * tie, its routes first. Spans nest or are disjoint, so the tightest is the
 * enclosing one, and a top-level decision has none ({-1, -1}).
 *
 * One pass over the spans, narrowest first, each taking the `after` items
 * in it that no narrower one took, so near-linear in decisions whatever the
 * spans, those of a malformed manifest that cross included (folder_model.py
 * `_narrowest` gives the same answers).
 */
function holdersOf(
  decisions: readonly ResolvedDecision[],
  spans: boolean,
): SpanRef[] {
  const parts: { start: number; end: number; by: SpanRef }[] = [];
  for (const { index, routes, shared } of decisions) {
    for (const { startIndex: start, endIndex: end } of routes)
      parts.push({ start, end, by: { decision: index, span: -1 } });
    if (!spans) continue;
    shared.forEach(({ startIndex: start, endIndex: end }, span) => {
      parts.push({ start, end, by: { decision: index, span } });
    });
  }
  parts.sort((a, b) => a.end - a.start - (b.end - b.start));
  const children = [...decisions].sort((a, b) => a.afterIndex - b.afterIndex);
  const found = decisions.map((): SpanRef => ({ decision: -1, span: -1 }));
  // By place in `children`, a place at or after it on the way to the next
  // one with no holder yet; one past the last ends the way.
  const onward = Array.from({ length: children.length + 1 }, (_, at) => at);
  const nextOpen = (from: number): number => {
    let at = from;
    while (onward[at] !== at) {
      onward[at] = onward[onward[at]];
      at = onward[at];
    }
    return at;
  };
  for (const { start, end, by } of parts) {
    let low = 0;
    for (let high = children.length; low < high; ) {
      const middle = (low + high) >> 1;
      if (children[middle].afterIndex < start) low = middle + 1;
      else high = middle;
    }
    for (
      let at = nextOpen(low);
      at < children.length && children[at].afterIndex <= end;
      at = nextOpen(at + 1)
    ) {
      const child = children[at].index;
      if (child === by.decision) continue; // never its own holder
      found[child] = by;
      onward[at] = at + 1;
    }
  }
  return found;
}

/**
 * Nests the decisions (`parent`, `holderSpan`), dropping each one a shared
 * span holds that does not lie inside it, a route or span of it outside
 * the span (docs/content-format.md, "Branches"; folder_model.py
 * `_keep_inside_spans`): where such a decision's routes belong is not
 * known, so they play as plain items. Dropping one can change another's
 * holder, so the nesting is worked out again until every decision a span
 * holds lies inside it. Returns the kept decisions, re-indexed, with
 * their `branches` entries.
 */
function keepInsideSpans(
  decisions: ResolvedDecision[],
  sources: Branch[],
): { decisions: ResolvedDecision[]; sources: Branch[] } {
  let table = decisions;
  let entries = sources;
  for (;;) {
    const holders = holdersOf(table, true);
    table.forEach((child, at) => {
      child.parent = holders[at].decision;
      child.holderSpan = holders[at].span;
    });
    const inside = table.map((child) => {
      if (child.holderSpan < 0) return true;
      const span = table[child.parent].shared[child.holderSpan];
      return [...child.routes, ...child.shared].every(
        (part) =>
          part.startIndex >= span.startIndex && part.endIndex <= span.endIndex,
      );
    });
    if (inside.every(Boolean)) return { decisions: table, sources: entries };
    entries = entries.filter((_, at) => inside[at]);
    table = table.filter((_, at) => inside[at]);
    table.forEach((decision, at) => {
      decision.index = at;
    });
  }
}

/**
 * A decision's `shared` and `sharedHolding` spans that resolve, in that
 * order (docs/content-format.md, "Branches"; `spanEntries`): an id, both
 * ends naming items in order, a known `result`,
 * and a join for a `"continue"` one. Any other is left out, so a route
 * naming it acts on its own `result`, as a player older than 1.15.0 does
 * (folder_model.py `_shared_spans`). `between: true` counts only on a
 * `shared` span with no `then` of a pure choice (no join); elsewhere the
 * span plays as any other.
 */
function resolveShared(
  branch: Branch,
  byId: ReadonlyMap<string, number>,
  continueAt: number,
): ResolvedSpan[] {
  const spans: ResolvedSpan[] = [];
  const plain = Array.isArray(branch.shared) ? branch.shared : [];
  for (const span of spanEntries(branch)) {
    if (typeof span?.id !== "string") continue;
    const startIndex = byId.get(span.start);
    const endIndex = byId.get(span.end);
    const result = span.result ?? "ending";
    if (startIndex === undefined || endIndex === undefined) continue;
    if (startIndex > endIndex) continue;
    if (result !== "ending" && result !== "return" && result !== "continue")
      continue;
    if (result === "continue" && continueAt < 0) continue;
    const between =
      span.between === true &&
      plain.includes(span) &&
      continueAt < 0 &&
      span.then === undefined;
    spans.push({ id: span.id, startIndex, endIndex, result, between });
  }
  return spans;
}

/**
 * A decision's span entries as written: its `shared` spans, then its
 * `sharedHolding` ones (since 1.16.0), the order `ResolvedDecision.shared`
 * keeps.
 */
function spanEntries(branch: Branch): readonly SharedSpan[] {
  return [
    ...(Array.isArray(branch.shared) ? branch.shared : []),
    ...(Array.isArray(branch.sharedHolding) ? branch.sharedHolding : []),
  ];
}

/**
 * Sets each route's and shared span's `then` (docs/content-format.md,
 * "Branches"; folder_model.py `_resolve_thens`): the span of that id of
 * its own decision or, failing that, of the nearest enclosing decision
 * that has one (up the `parent` chain, through routes and spans). The
 * continuing route's names a span of its own decision whose span `then`s,
 * each naming a span of its own decision, lead to a `"continue"` one, so
 * that it still joins at `continueAt`. A span's never names itself, and
 * no `then` names a span that leads back, through `then`s inside or of
 * the spans it reaches, into a span holding the route or span naming it
 * (a reading would go round for ever). Any other `then` reads as absent,
 * as a player older than 1.15.0 reads every route's and one older than
 * 1.16.0 every span's.
 */
function resolveThens(
  resolved: ResolvedDecision[],
  sources: readonly Branch[],
): void {
  const find = (decision: ResolvedDecision, name: unknown): SpanRef | null => {
    if (typeof name !== "string") return null;
    let holder = decision;
    for (let depth = 0; depth <= resolved.length; depth += 1) {
      const at = holder.shared.findIndex((span) => span.id === name);
      if (at >= 0) return { decision: holder.index, span: at };
      if (holder.parent < 0) return null;
      holder = resolved[holder.parent];
    }
    return null;
  };
  type Site = {
    decision: ResolvedDecision;
    span: boolean;
    at: number;
    target: SpanRef;
  };
  const sites: Site[] = [];
  // Spans' `then`s first, so the continuing route's chain is known when
  // its own `then` is checked.
  resolved.forEach((decision, position) => {
    const entries = spanEntries(sources[position]);
    decision.shared.forEach((span, at) => {
      const entry = entries.find((raw) => raw?.id === span.id);
      const target = find(decision, entry?.then);
      if (
        target !== null &&
        !(target.decision === decision.index && target.span === at)
      )
        sites.push({ decision, span: true, at, target });
    });
  });
  resolved.forEach((decision, position) => {
    sources[position].routes.forEach((route, routeIdx) => {
      const target = find(decision, route.then);
      if (target === null) return;
      if (
        routeIdx === decision.continuingRoute &&
        !continuesAt(resolved, decision, target)
      )
        return;
      sites.push({ decision, span: false, at: routeIdx, target });
    });
  });
  const key = (ref: SpanRef) => `${ref.decision}:${ref.span}`;
  const edges = new Map<string, SpanRef[]>();
  const reaches = (start: SpanRef, goals: ReadonlySet<string>): boolean => {
    const todo = [start];
    const met = new Set([key(start)]);
    while (todo.length > 0) {
      const here = todo.pop() as SpanRef;
      if (goals.has(key(here))) return true;
      for (const next of edges.get(key(here)) ?? []) {
        if (met.has(key(next))) continue;
        met.add(key(next));
        todo.push(next);
      }
    }
    return false;
  };
  const holding = spansHolding(
    resolved,
    sites.map(({ decision, span, at }) =>
      span ? decision.shared[at] : decision.routes[at],
    ),
  );
  const startOf = (ref: SpanRef): number =>
    resolved[ref.decision].shared[ref.span].startIndex;
  // While every `then` kept so far goes from the spans holding it to one
  // starting later, no way on from a span leads to one starting earlier, so
  // a `then` that does the same needs no search.
  let backwards = false;
  for (const [position, site] of sites.entries()) {
    const holders = holding[position];
    const to = startOf(site.target);
    const later = holders.every((holder) => startOf(holder) < to);
    if (
      (backwards || !later) &&
      holders.length > 0 &&
      reaches(site.target, new Set(holders.map(key)))
    )
      continue;
    if (!later) backwards = true;
    for (const holder of holders) {
      const list = edges.get(key(holder)) ?? [];
      list.push(site.target);
      edges.set(key(holder), list);
    }
    if (site.span) site.decision.shared[site.at].then = site.target;
    else site.decision.routes[site.at].then = site.target;
  }
}

/**
 * By part (a route or a shared span), the shared spans holding all of it, a
 * span itself among them: one pass over parts and spans by their starts,
 * keeping the spans not yet past their end.
 */
function spansHolding(
  resolved: readonly ResolvedDecision[],
  parts: readonly { startIndex: number; endIndex: number }[],
): SpanRef[][] {
  const spans = resolved
    .flatMap(({ index, shared }) =>
      shared.map((span, at) => ({
        start: span.startIndex,
        end: span.endIndex,
        ref: { decision: index, span: at },
      })),
    )
    .sort((a, b) => a.start - b.start);
  const found: SpanRef[][] = parts.map(() => []);
  let next = 0;
  let open: typeof spans = [];
  for (const at of parts
    .map((_, position) => position)
    .sort((a, b) => parts[a].startIndex - parts[b].startIndex)) {
    const { startIndex, endIndex } = parts[at];
    for (; next < spans.length && spans[next].start <= startIndex; next += 1)
      open.push(spans[next]);
    open = open.filter((span) => span.end >= startIndex);
    for (const { end, ref } of open) if (end >= endIndex) found[at].push(ref);
  }
  return found;
}

/**
 * Whether the span chain from `ref` (each span's `then`) stays in
 * `decision`'s own spans and ends in a `"continue"` one.
 */
function continuesAt(
  resolved: readonly ResolvedDecision[],
  decision: ResolvedDecision,
  ref: SpanRef,
): boolean {
  let at: SpanRef | undefined = ref;
  for (let depth = 0; depth <= decision.shared.length; depth += 1) {
    if (at === undefined || at.decision !== decision.index) return false;
    const span: ResolvedSpan = resolved[at.decision].shared[at.span];
    if (span.then === undefined) return span.result === "continue";
    at = span.then;
  }
  return false;
}

/**
 * Sets each decision's `follows` and `takes` from its entry's `follows` and
 * its routes' `when` (docs/content-format.md, "Branches"), where the table
 * is sound: the followed decision is another, earlier in array order (its
 * `after` first) and not one enclosing this decision; every `when` entry
 * names a route of it, or is a path through decisions nested in its routes
 * (`takesFor`), no outcome twice; at most one route has no `when`; and an
 * outcome no route takes has a `continueAt` to pass on to. Anything else
 * leaves the decision ordinary.
 */
function resolveFollows(
  resolved: ResolvedDecision[],
  sources: readonly Branch[],
): void {
  const byId = new Map<string, number>();
  for (const decision of resolved) {
    if (!byId.has(decision.id)) byId.set(decision.id, decision.index);
  }
  // Enclosing counts route spans only here (a decision inside a span of
  // the followed one may follow it): the route parents.
  const holders = holdersOf(resolved, false);
  resolved.forEach((decision, position) => {
    const named = sources[position].follows;
    if (typeof named !== "string") return;
    const followedIndex = byId.get(named);
    if (followedIndex === undefined) return;
    const followed = resolved[followedIndex];
    if (followed.afterIndex >= decision.afterIndex) return; // itself too
    for (
      let parent = holders[decision.index].decision, depth = 0;
      parent >= 0 && depth < resolved.length;
      parent = holders[parent].decision, depth += 1
    ) {
      if (parent === followed.index) return; // it encloses this decision
    }
    const takes = takesFor(followed, sources[position].routes, resolved, byId);
    if (takes === null) return;
    if (takesPass(takes) && decision.continueAt < 0) return;
    decision.follows = followed.index;
    decision.takes = takes;
  });
}

/** `Take` while `takesFor` builds it: undefined where nothing names it yet. */
type DraftTake = number | undefined | { decision: number; takes: DraftTake[] };

/**
 * For each route of `followed`, what the routes among `routes` take there
 * (`Take`). A `when` entry is a route id of `followed`, or a path: that
 * route id, then a decision whose `after` item lies in the route's span and
 * one of its route ids, and so on, ending on a route id. An outcome is
 * named once: a route named whole, or the same path twice, or a route
 * named whole and a path below it, or one route refined by two different
 * nested decisions, is unsound. The `when`-less route takes every outcome
 * no route names, at any depth; a nested decision whose routes all go to
 * one route is that route. Null when the `when` lists are unsound.
 */
function takesFor(
  followed: ResolvedDecision,
  routes: readonly Route[],
  resolved: readonly ResolvedDecision[],
  byId: ReadonlyMap<string, number>,
): Take[] | null {
  const root: DraftTake[] = followed.routes.map(() => undefined);
  let rest = -1;
  for (let routeIdx = 0; routeIdx < routes.length; routeIdx += 1) {
    const when = routes[routeIdx].when;
    if (when === undefined) {
      if (rest >= 0) return null; // two routes without `when`
      rest = routeIdx;
      continue;
    }
    if (!Array.isArray(when) || when.length === 0) return null;
    for (const entry of when as readonly unknown[]) {
      const path = typeof entry === "string" ? [entry] : entry;
      if (
        !Array.isArray(path) ||
        path.length % 2 === 0 ||
        (typeof entry !== "string" && path.length < 3) ||
        !path.every((id) => typeof id === "string")
      )
        return null;
      let decision = followed;
      let draft = root;
      for (let step = 0; ; step += 2) {
        const at = decision.routes.findIndex(
          (route) => route.id === path[step],
        );
        if (at < 0) return null;
        const slot = draft[at];
        if (step + 1 === path.length) {
          if (slot !== undefined) return null; // named twice, or below too
          draft[at] = routeIdx;
          break;
        }
        const nested = byId.get(path[step + 1]);
        if (nested === undefined) return null;
        const inner = resolved[nested];
        const route = decision.routes[at];
        if (
          inner.afterIndex < route.startIndex ||
          inner.afterIndex > route.endIndex
        )
          return null; // not nested in that route
        if (slot === undefined) {
          const node = {
            decision: nested,
            takes: inner.routes.map((): DraftTake => undefined),
          };
          draft[at] = node;
          draft = node.takes;
        } else if (typeof slot === "object" && slot.decision === nested) {
          draft = slot.takes;
        } else {
          return null; // named whole, or refined by another decision
        }
        decision = inner;
      }
    }
  }
  const fill = (draft: readonly DraftTake[]): Take[] =>
    draft.map((slot): Take => {
      if (slot === undefined) return rest;
      if (typeof slot === "number") return slot;
      const takes = fill(slot.takes);
      const first = takes[0];
      return typeof first === "number" && takes.every((take) => take === first)
        ? first
        : { decision: slot.decision, takes };
    });
  return fill(root);
}

type Listener = (state: MachineState) => void;

function clamp(value: number, low: number, high: number): number {
  return Math.min(Math.max(value, low), high);
}

/** A finite integer, or `fallback` for anything a stored value can be. */
function asIndex(value: unknown, fallback: number): number {
  return typeof value === "number" && Number.isFinite(value)
    ? Math.trunc(value)
    : fallback;
}

export {
  AUTO_PICK_MIN_MS,
  AUTO_PICK_SHOW_MS,
  CHOICE_BASE_MS,
  CHOICE_PER_ROW_MS,
  choiceCountdownMs,
} from "./choicetext";

/** Route sets by decision as sorted, frozen `RouteSet`s (empty sets left out). */
function routeSets(
  map: ReadonlyMap<number, ReadonlySet<number>>,
): readonly RouteSet[] {
  return Object.freeze(
    [...map.entries()]
      .filter(([, routes]) => routes.size > 0)
      .sort((a, b) => a[0] - b[0])
      .map(([decision, routes]) =>
        Object.freeze({
          decision,
          routes: Object.freeze([...routes].sort((a, b) => a - b)),
        }),
      ),
  );
}

/**
 * One screen of the timeline walk (docs/plan.md Phase 27): an item, or a
 * decision's choice screen. `next` is the route the walk takes from the
 * choice screen (-1: past a pure choice's menu region), `via` the
 * returning route whose end led back to it (-1: reached from `after`;
 * past the routes' indices, a shared span of the decision, `viaEnd`), and
 * `over` the item it stands at where that is not the end `via` names
 * (`PendingChoice.over`). The item drawn under it is `drawnOf`'s.
 */
type Screen =
  | { readonly kind: "item"; readonly index: number }
  | {
      readonly kind: "choice";
      readonly decision: number;
      readonly next: number;
      readonly via: number;
      readonly over?: number;
    };

/** A choice screen of the walk. */
type ChoiceScreen = Extract<Screen, { readonly kind: "choice" }>;
/** An item screen of the walk. */
type ItemScreen = Extract<Screen, { readonly kind: "item" }>;

/**
 * The `via` of a choice screen a route going back to an enclosing decision
 * offers (`returnTo`, since 1.18.0; `returnToChoice`, `afterRouteEnd`): it
 * stands at the item the step left (`over`), as a re-offer from a span's
 * end does, and reads as no route's end, as -1 does; it is drawn over its
 * decision's `after` item (`drawnOf`).
 */
const BACK_VIA = -2;

function itemScreen(index: number): Screen {
  return { kind: "item", index };
}

/**
 * A step into an item from a route of a decision (the timeline's joins): a
 * route end, or a pure choice's screen past its menu region.
 */
interface Join {
  readonly from: Screen;
  readonly decision: number;
  readonly route: number;
  /**
   * Set on a join from a shared span's end (or a pure choice's screen past
   * its region reached from one): that span, whose way in `route` is.
   */
  readonly span?: SpanRef;
}

/**
 * The arrival kind of a forward step (`ArrivalKind`): Space and auto-forward
 * `read`, a skip burst's dwell `skip`. The join or close the step reaches
 * arrives the same way.
 */
type Flow = "read" | "skip";

/**
 * The transition kind of the join or close a forward step reaches: a read
 * step's is an `advance`, so the item there is read now and its media
 * plays again below the seen edge (docs/plan.md Phase 60 item 9d); skip's
 * stays `nav`, a fast traverse.
 */
const flowTransition = (flow: Flow): TransitionKind =>
  flow === "read" ? "advance" : "nav";

export function createMachine(options: MachineOptions): Machine {
  const { items } = options;
  // Copied, and copied again on every setSettings(): the caller keeps
  // owning the object it passed (main.ts persists it), and later mutation
  // of it cannot silently retime the timeline.
  let settings: MachineSettings = { ...options.settings };
  const scheduler = options.scheduler ?? defaultScheduler;
  /** A test's time scale (`MachineOptions.timeScale`). */
  const timeScale = options.timeScale ?? 1;
  /** The words shown (`setWords`); null for the manifest's own. */
  let words: MachineWords | null = options.words ?? null;
  /** A decision's prompt as drawn. */
  const promptOf = (decision: ResolvedDecision): string =>
    words === null
      ? decision.prompt
      : words.prompt(decision.id, decision.prompt);
  /** A route's label as drawn. */
  const labelOf = (decision: ResolvedDecision, route: ResolvedRoute): string =>
    words === null
      ? route.label
      : words.label(decision.id, route.id, route.label);
  /** The tracks a voice hold reads its length from. */
  const voiceTracks = options.audio?.tracks;
  /** Whether the reader hears voice lines (`setVoiceAudible`). */
  let voiceAudible = false;
  /** The spoken line's hold (`setSpokenHold`), null for none. */
  let spokenHold: { index: number; until: number } | null = null;
  const count = items.length;
  // The items that move on by themselves (`moveOn`, docs/content-format.md
  // "Timing"): never a place to stop (`stopFor`, the wheel).
  const timedAt = items.map(isTimed);
  const decisions = resolveDecisions(items, options.branches ?? []);
  /** Decisions keyed by the item index they fire on, in table order. */
  const byAfter = new Map<number, number[]>();
  for (const decision of decisions) {
    const list = byAfter.get(decision.afterIndex);
    if (list === undefined) byAfter.set(decision.afterIndex, [decision.index]);
    else list.push(decision.index);
  }

  /**
   * Every route's and shared span's first and last item, and every
   * decision's menu-region end (`regionEnd`), for the unseen-content rules
   * (`unseenTarget`) and where the story stops (`nothingFollows`).
   */
  const routeStarts = new Set<number>();
  const routeEnds = new Set<number>();
  for (const decision of decisions) {
    for (const span of [...decision.routes, ...decision.shared]) {
      routeStarts.add(span.startIndex);
      routeEnds.add(span.endIndex);
    }
  }
  const regionEnds = decisions.map(regionEnd);
  /**
   * The decisions deepest first, so each nested decision comes before the
   * one holding it: the order a restore checks completions in (`reachedEnd`).
   */
  const innerFirst = [...decisions].sort((a, b) => depthOf(b) - depthOf(a));
  function depthOf(decision: ResolvedDecision): number {
    let depth = 0;
    for (
      let parent = decision.parent;
      parent >= 0 && depth < decisions.length;
      parent = decisions[parent].parent
    )
      depth += 1;
    return depth;
  }
  /** By decision, the decisions it holds directly, in a route or a span. */
  const nestedIn: ResolvedDecision[][] = decisions.map(() => []);
  for (const decision of decisions)
    if (decision.parent >= 0) nestedIn[decision.parent].push(decision);
  /**
   * The innermost route enclosing each item, or null at the top level.
   * Spans nest or are disjoint, so the narrowest span holding an item is
   * the innermost, and the frames around it chain outwards through each
   * decision's own `after` item (`framesAround`).
   */
  const innermost: (Frame | null)[] = new Array<Frame | null>(count).fill(null);
  {
    const width = new Array<number>(count).fill(Infinity);
    for (const decision of decisions) {
      decision.routes.forEach((route, routeIdx) => {
        const span = route.endIndex - route.startIndex;
        for (let i = route.startIndex; i <= route.endIndex; i += 1) {
          if (span < width[i]) {
            width[i] = span;
            innermost[i] = { decision: decision.index, route: routeIdx };
          }
        }
      });
    }
  }

  /**
   * Whether each item lies in a filler route going back to an enclosing
   * decision (`returnTo` with `filler`, since 1.19.0; every route going
   * back in 1.18.0): Play all routes never picks such a route, so `u` and
   * the end card leave its items alone (`reachableUnseen`, `endCardView`).
   * A route going back with content counts as any route does.
   */
  const fillerItem = new Array<boolean>(count).fill(false);
  for (const decision of decisions)
    for (const route of decision.routes)
      if (route.filler === true)
        for (let i = route.startIndex; i <= route.endIndex; i += 1)
          fillerItem[i] = true;

  /**
   * The narrowest shared span holding each item, or null
   * (docs/content-format.md, "Branches"): the spans of one decision are
   * disjoint and lie outside every route of it, and since 1.16.0 a span
   * may hold decisions with spans of their own, inside it.
   */
  const spanAt: (SpanRef | null)[] = new Array<SpanRef | null>(count).fill(
    null,
  );
  /**
   * The narrowest route span or shared span holding each item, or null on
   * the main line: what the item is read inside (`framesAround`).
   */
  const holderAt: (Holder | null)[] = new Array<Holder | null>(count).fill(
    null,
  );
  {
    const width = new Array<number>(count).fill(Infinity);
    const spanWidth = new Array<number>(count).fill(Infinity);
    for (const decision of decisions) {
      decision.routes.forEach((route, routeIdx) => {
        const span = route.endIndex - route.startIndex;
        for (let i = route.startIndex; i <= route.endIndex; i += 1) {
          if (span < width[i]) {
            width[i] = span;
            holderAt[i] = {
              frame: { decision: decision.index, route: routeIdx },
            };
          }
        }
      });
      decision.shared.forEach((span, at) => {
        const wide = span.endIndex - span.startIndex;
        const ref = { decision: decision.index, span: at };
        for (let i = span.startIndex; i <= span.endIndex; i += 1) {
          if (wide < spanWidth[i]) {
            spanWidth[i] = wide;
            spanAt[i] = ref;
          }
          if (wide < width[i]) {
            width[i] = wide;
            holderAt[i] = { ref };
          }
        }
      });
    }
  }
  /** How many shared spans there are: as long as a chain gets (`chainOf`). */
  const spanCount = decisions.reduce((n, { shared }) => n + shared.length, 0);
  /**
   * The routes reading each span, by decision and span (the LEADS of the
   * span): a route whose `then` names it, or names a span whose own `then`
   * goes on to it, and so on (`chainOf`); any of them may be the route a
   * reader in the span picked. And, by decision, the leads of its
   * `"continue"` spans that end a chain: a completed one has passed the
   * decision (`decisionPassed`).
   */
  const leads: Frame[][][] = decisions.map((decision) =>
    decision.shared.map(() => []),
  );
  const passers: Frame[][] = decisions.map(() => []);
  for (const decision of decisions) {
    decision.routes.forEach((route, routeIdx) => {
      if (route.then === undefined) return;
      const frame = { decision: decision.index, route: routeIdx };
      const chain = chainOf(route.then);
      for (const ref of chain) leads[ref.decision][ref.span].push(frame);
      const last = chain[chain.length - 1];
      if (spanOf(last).result === "continue")
        passers[last.decision].push(frame);
    });
  }

  const listeners = new Set<Listener>();
  let cursor = 0;
  // The kind of the step that made `cursor` current. The start position is an
  // arrival like any other, not an advance — and it is at the seen edge, so
  // the renderer plays it either way.
  let transition: TransitionKind = "nav";
  /**
   * How the screen on show was reached, for the sound (`Machine.arrival`):
   * set by `showItem` and `showScreen`, the only arrivals after the load,
   * which is arrival 1, a jump.
   */
  let arrival: Arrival = Object.freeze({ kind: "jump", number: 1 });
  /** Every item index shown so far, in any route (the seen set). */
  const visited = new Set<number>();
  /**
   * The seen set's join log (docs/plan.md Phase 46, `seenSince`): each
   * index in the order it joined `visited` in this machine. A load's
   * restored set is not in it; a restore's additions are.
   */
  const seenLog: number[] = [];
  /** `max(visited)`, -1 when nothing has been shown: the wheel's ceiling. */
  let highestSeen = -1;
  /**
   * The route LAST PICKED at each decision (header, "Timeline"): a pick,
   * a play-all auto-pick or a `u` landing sets it; the wheel follows it.
   */
  const lastPick = new Map<number, number>();
  /**
   * The item reading last stepped from onto each item that several ends
   * join into (`joinsTo`), in this machine: of two ways back that both
   * follow the last picks, the walk comes by the one reading came by
   * (`backwardOf`; docs/plan.md Phase 63 item 8c). A restore records none,
   * so the walk keeps story order among them.
   */
  const cameFrom = new Map<number, number>();
  /**
   * The music and ambience resolver (machine/sound.ts), built on the first
   * `targetSound()` of a manifest whose items carry audio; null before
   * that and always without audio. It walks the wheel's own path back
   * (`stepBack`), so it forgets its answers when the inputs of that path
   * change: a last pick (`setLastPick`), a replaced seen set, a first sight
   * of an item (`markShown`).
   */
  let sound: SoundResolver | null = null;
  /**
   * The picture resolver (machine/pathback.ts): for a `text` item, the
   * nearest media item at or before it on the same path back as the
   * sound's (`visualAt`). Built on the first `text` item resolved in a
   * manifest with decisions; it forgets its answers as `sound` does.
   */
  let pictures: PathLookup | null = null;
  /** Whether any item carries audio: settled by the first `targetSound()`. */
  let audible: boolean | null = null;
  /** The target for the arrival it was resolved at. */
  let soundFor: { arrival: Arrival; target: TargetSound } | null = null;

  /**
   * The played-this-pass record as it stood when the current walk began
   * (the first wheel step or `e` since reading last moved), or null while
   * reading: each walked-to screen shows this record rewound to it
   * (`passAt`), so walking back and forth again loses nothing.
   */
  let passBase: readonly RouteSet[] | null = null;
  /**
   * Where that walk began, in a story read by whole routes: walked back
   * there, reading goes on as if the reader had not left (`leaveReading`).
   */
  let walkedFrom: { index: number; jumps: number; offered: number } | null =
    null;
  /** The routes reading was in the middle of as that walk began. */
  let leftHalfway: readonly Way[] = [];
  /** The item it began at: a jump back to it leaves nothing. */
  let leftAt = -1;
  /** The routes open as it began, which a walk out of them leaves unread. */
  let leftOpen: readonly Frame[] = [];
  /** What had played this pass as it began. */
  let leftPlayed: readonly RouteSet[] = [];
  let settled = false;
  /**
   * The arrival (`Machine.arrival`) at which the story ended on an item no
   * route ends on (`closeIfPureAndComplete`); -1 for none.
   */
  let overAt = -1;
  /** Open decision contexts, outermost first — the nesting stack. */
  const stack: Frame[] = [];
  /** Which route indices of each decision have been played, by decision. */
  const played = new Map<number, Set<number>>();
  /**
   * Which route indices of each decision have been COMPLETED — the reader
   * stepped off the route's last item from inside it (`handleRouteEnd`).
   * Entering is not completing: `played` marks on entry, this set marks on
   * reaching the route end. It exists for one rule (docs/plan.md Phase 18,
   * Branches): "Return to main route" is offered only once the decision's
   * CONTINUING route has been completed at least once — a continuation the
   * reader has not reached the end of is not a place to "return" to;
   * picking the continuing route is the way forward there.
   */
  const completed = new Map<number, Set<number>>();
  /**
   * The routes PLAYED THIS PASS, by decision (docs/plan.md Phase 22). `played`
   * and `completed` are cumulative — the rows' seen marks, the return row,
   * the end card and `u` — and never rewind. This record drives only the
   * route FLOW: play-all's next pick, whether a route end re-offers or a
   * pure menu closes (the all-played rule). It grows during forward play,
   * so a pass enters each route of a decision at most once under play-all,
   * and the wheel rewinds it to the screen walked to (`passAt`): reading on
   * from before a decision plays every route again, like the first time.
   */
  const passPlayed = new Map<number, Set<number>>();
  /** `passPlayed` as frozen `RouteSet`s, kept until it changes. */
  let passExport: readonly RouteSet[] | null = null;
  let pendingChoice: PendingChoice | null = null;
  let skipping = false;
  /**
   * Skip mode on while a choice is open (docs/plan.md Phase 43): Tab on the
   * choice, or a burst that a play-all choice carries on through. Nothing
   * runs until the answer; the first item the answer shows (`showItem`)
   * then starts the burst, or turns the mode off when it has nothing seen
   * to run through. Every way of leaving the choice unanswered clears it.
   */
  let skipArmed = false;
  /**
   * The burst running is a shared span's own (docs/content-format.md,
   * "Branches"): under Play all routes a later route of a pass reaching a
   * span read already this pass skips through it (`enterSpan`), and
   * `MachineState.readAgain` says so while `skipping` lasts. Set as the
   * burst starts (`showItem`, from `spanSkipArm`), cleared by any other
   * start (`toggleSkip`) and at the span's end (`endSpan`).
   */
  let spanSkip = false;
  /** `skipArmed` was set by `enterSpan`: the burst it starts is the span's. */
  let spanSkipArm = false;
  /** The route whose span it is: a test read inside may have its own. */
  let spanSkipBy: Frame | null = null;
  /**
   * The route frame that last led into each shared span (`leadInto`), by
   * `spanKey`: where a span's end walks out to and which routes it opens
   * again (`spanReturn`, `endSpan`; docs/plan.md Phase 61 item 13b), the
   * frames a walk or a jump into the span opens and the walk's way back
   * out of its start and its end (`framesAround`, `lastPickJoin`; item
   * 13c). Set by reading into the span (`enterSpan`) and by the open
   * frames a walk or a jump leaves and lands in (`noteLeads`): a route
   * walked or jumped into is the lead, and a span walked or jumped into
   * keeps the lead it had. Not saved: a restore rebuilds it from the saved
   * frames (`applyContext`), and a span no record names falls back to
   * `spanLead`.
   */
  const enteredBy = new Map<string, Frame>();
  /** Whether any decision has a between-only span (`positionally`). */
  const hasBetween = decisions.some((decision) =>
    decision.shared.some((span) => span.between),
  );
  /**
   * For each between-only span, by `spanKey`, the span and the route the
   * reader is inside it from (`enterSpan`, or reading, a walk, a jump or a
   * restore landing in it, `noteBetweenAt`), kept while the reader stays
   * in the span or a wheel step takes them back out of it to that route's
   * last item, and forgotten at any other landing (`noteBetweenAt`) or
   * when reading on skips the span (`handleRouteEnd`). The walk goes back
   * into the span from that route's end even once every route has played
   * (`walkSkipsBetween`), so a step back out of a span the reader stands
   * in comes forward to it again; elsewhere the walk skips it as reading
   * on would. Not saved: a restore inside the span notes it again.
   */
  const betweenIn = new Map<string, { ref: SpanRef; frame: Frame }>();
  /**
   * The routes and shared spans the reader is inside without having
   * entered them (docs/plan.md Phase 61 item 13d), by `strayKey`: a join
   * that lands past a decision's `after` item, on a route's or a span's
   * first item or within it (a far `continueAt`), reads on there with no
   * frame for that route and, in a span, no lead. The walk shows such an
   * item with the frames reading had (`framesAround`) and steps off its
   * route's or span's end as reading does (`holderIn`). Set on every item
   * reading shows (`noteStrays`); a route entered by its choice, by a
   * walk through its choice screen or by a jump is entered again. Not
   * saved: a restore works it out from the saved frames.
   */
  let strays = new Set<string>();
  /**
   * How `lastRouteSpan` reads a span's lead: the reader's (`leadInto`),
   * or, while the walk's static tables are built, each answer in turn.
   */
  let spanLeadMode: "dynamic" | "inside" | "outside" = "dynamic";
  /**
   * How the walk reads a route's end before a between-only span
   * (`walkSkipsBetween`): as reading on would now (`skipsBetween`), or,
   * while the walk's static tables are built, each answer in turn.
   */
  let betweenMode: "dynamic" | "play" | "skip" = "dynamic";
  /** Whether any decision tests an earlier pick (`whole`). */
  const hasTests = decisions.some((decision) => decision.follows >= 0);
  /** `choiceReach` by where the walk asks it, built on first use. */
  let reachTables: FollowTables | null = null;
  /** The items a forward step may do more at than go to the next one. */
  let eventItems: readonly number[] | null = null;
  /**
   * What Play all routes keeps of the routes it follows (header, "Whole
   * routes"). Its `reads` are in `reads`, and of its `jumps` the wheel has
   * the first `jumpsBehind` behind it.
   */
  let following: FollowRecord = NOTHING_FOLLOWED;
  let reads = createReadRuns([]);
  let jumpsBehind = 0;
  /**
   * What was followed as Play all routes was turned off, for turning it on
   * again (`unpark`): the record in force, with the item it was `parked` on,
   * and the jumps behind; and `here`, until reading moves on, the place it
   * goes back to as it was: the arrival on show and the picks its detours
   * put in force.
   */
  let parked: {
    record: FollowRecord & { parked: { at: number } };
    jumpsBehind: number;
    here: { arrival: number; picks: readonly PickChange[] } | null;
  } | null = null;
  /** `MachineState.jumped` now, and for the item about to be shown. */
  let jumpShown: JumpView | null = null;
  let jumpNext: JumpView | null = null;
  /**
   * Set while `walkOn` takes the story's steps without showing them: an
   * arrival, a choice or an end is then noted in `landing`, and what the
   * steps change can be put back (`rollback`): `undo` holds how, and
   * `picksBefore` the pick each decision changed had.
   */
  let working = false;
  let landing: Landing | null = null;
  let undo: (() => void)[] = [];
  let picksBefore = new Map<number, number>();
  /**
   * While `working`: whatever was read this pass is passed, in a shared
   * span another route of its decision led into, or on from where a detour
   * left.
   */
  let passesRead = false;
  /** While `working`: a detour has ended in this walk. */
  let asideEnded = false;
  /** The skip mode last reported to `onSkipChange` (off at construction). */
  let skipReported = false;
  const skipListeners = new Set<(on: boolean) => void>();
  let holdElapsed = false;
  /** `mediaEnded()` calls counted for the standalone video under the cursor. */
  let endedCount = 0;
  /**
   * The active segment of the video on screen, an index into its
   * `segments`, or null (docs/plan.md Phase 49): set by a segment step
   * (`showSegment`), cleared wherever `endedCount` restarts, so on every
   * arrival and on every fresh view of the item (skip on or off).
   */
  let segment: number | null = null;
  /**
   * The line under the cursor shown in parts (docs/plan.md Phase 66 item
   * 6): its parts (`textParts` of its text as drawn) and the one on
   * screen. Set only when reading on arrives at a line whose text has more
   * than one part or moves on by itself (`{nw}`); null on every other
   * arrival, while skipping, and for a line of one part that waits.
   */
  let linePart: { parts: readonly TextPart[]; index: number } | null = null;
  /** When the part on screen appeared (`showPart`; `beginItem`). */
  let partShownAt = Date.now();
  /** The stage's video clock (`Machine.setVideoClock`); null: none plays. */
  let videoClock: (() => number | null) | null = null;
  /** `Machine.setSkipStage`; null: a burst paces by its dwell alone. */
  let skipStage: SkipStage | null = null;
  /**
   * The burst has shown one picture of the run of timed items the cursor is
   * in (`moveOn`), so it passes the rest of the run (`skipStopsAt`).
   */
  let timedShown = false;
  let timer: unknown = null;
  // When the timer now running was armed for the item under the cursor.
  // setSettings() re-arms from this instant, so the new settings act as
  // if they had held since the item began (the interface docs). Time
  // enters only through scheduler and Date.now, both fakeable in tests.
  let timerArmedAt = 0;
  // When the item under the cursor first appeared (`beginItem()`): the
  // anchor `a` measures from when it turns auto on (docs/plan.md Phase 20),
  // so the time already shown — help or settings time included, since a
  // pause does not move it — counts toward the item's hold. The start
  // item appears as the machine is built.
  let itemShownAt = Date.now();
  // When the media item that STARTED the current text chain became current
  // (the chain head), or null when the cursor is not inside such a chain:
  // the anchor for a video's `minPlaySeconds` chain-exit floor (Phase 15).
  // Like `timerArmedAt` it is a machine-time instant; the floor's remaining
  // time is derived from it, so a settings re-arm never resets the wait.
  let chainHeadAt: number | null = null;
  // Auto-forward mode (Phase 13b): absent/false is manual — the documented
  // default (docs/player.md, "Reading"): items wait for the reader until `a`.
  let autoAdvance = options.autoAdvance === true;
  const autoListeners = new Set<(on: boolean) => void>();
  // The one writer of `autoAdvance` after construction: a real flip tells
  // the `onAutoAdvanceChange` listeners (the auto-forward pill).
  function setAutoFlag(on: boolean): void {
    if (autoAdvance === on) return;
    autoAdvance = on;
    reportAuto(on);
  }
  function reportAuto(on: boolean): void {
    if (destroyed) return;
    for (const listener of [...autoListeners]) listener(on);
  }
  /**
   * Tells the `onSkipChange` listeners (the skip pill) when skip mode — a
   * burst running or armed on a choice — differs from what they last
   * heard. `emit()` calls it after its subscribers, so a flip is reported
   * once its state is out; the few flips that change no state (Tab on a
   * choice) call it themselves.
   */
  function reportSkip(): void {
    const on = skipping || skipArmed;
    if (on === skipReported || destroyed) return;
    skipReported = on;
    for (const listener of [...skipListeners]) listener(on);
  }
  // The help screen's freeze (Phase 13b): while paused nothing arms.
  let paused = false;
  // How long the timed item under the cursor had shown when a menu paused
  // its clock (`moveOn`): closing the menu runs the rest. Null when no
  // timed clock was running then; a new item drops it (`beginItem`).
  let timedShownMs: number | null = null;
  // Skip's zero-time text steps (docs/plan.md Phase 18) run as a loop inside
  // `runSkip()` rather than as 0 ms timers: `skipStepping` marks that loop,
  // and `zeroStepDue` is set by `armTimer()` when the item just shown wants
  // a zero dwell, so the loop takes the next step at once.
  let skipStepping = false;
  let zeroStepDue = false;
  /**
   * The play-all auto-pick on the open choice (docs/plan.md Phase 18): a
   * countdown, then the picked row highlighted, then its own timer enters
   * the route. Only a live opening has one; a replayed choice screen waits
   * for the reader like any other.
   */
  let autoPick: {
    decision: number;
    toRoute: number;
    /**
     * The route that just ended (a re-offer; through a shared span, the
     * route that led into it), or null on a first fire.
     */
    back: Frame | null;
    picked: boolean;
    /**
     * A skip burst was running: no countdown. Whether the entry resumes it
     * is `skipArmed`'s (Tab on the choice can drop or add it).
     */
    resumeSkip: boolean;
    ms: number;
    armId: number;
  } | null = null;
  let autoPickTimer: unknown = null;
  let autoPickArms = 0;
  let destroyed = false;
  // The walk's static tables, built on first use (`joinsTo`, `passesInto`,
  // `spanStarting`): declared before the start landing, which may walk
  // back from a timed item (`stopFor`).
  let joinsInto: Map<number, Join[]> | null = null;
  let passesTo: Map<number, ResolvedDecision[]> | null = null;
  let spanStarts: Map<number, SpanRef> | null = null;
  // Start position. A stored context is authoritative: its `lastShown`
  // (under its open choice, if any) is where the reader left off. Otherwise a persisted frontier marks a seen
  // prefix, and the load starts on its last shown item. With neither, this is
  // the first-ever load: item 0, shown, so the frontier is one past it.
  // A URL start (`startAt`) replaces only the landing: the restore runs as
  // ever, then the item is entered as `u` enters its target.
  const { startAt } = options;
  const urlStart =
    startAt !== undefined &&
    Number.isInteger(startAt) &&
    startAt >= 0 &&
    startAt < count
      ? startAt
      : -1;
  if (count > 0) {
    if (options.resumeContext !== undefined) {
      applyContext(options.resumeContext, false);
      if (urlStart < 0) {
        reopenChoice(options.resumeContext);
        settled = true; // a resume landing was already read, as with a frontier
        autoPickLiveChoice(); // play-all carries on from a live choice
      }
    } else if (options.resumeFrontier !== undefined) {
      const frontier = clamp(options.resumeFrontier, 1, count);
      for (let index = 0; index < frontier; index += 1) visited.add(index);
      highestSeen = frontier - 1;
      cursor = stopFor(frontier - 1).index; // a timed item's stop
      settled = true;
    } else if (urlStart < 0) {
      markShown(0);
    }
    if (urlStart >= 0) {
      // `showItem` without its emit: nothing listens yet, and the state
      // snapshot below is the first. A timed item's stop.
      const target = landingAt(urlStart);
      enterRoutesAround(target, false);
      cursor = target;
      transition = "advance";
      settled = false;
      markShown(target);
    }
  }
  // The start position is an arrival like any other (Phase 15): a chain
  // entered at start — resumed or fresh — measures its floor from now.
  if (count > 0) chainHeadAt = chainHeadMarkFor(cursor, false);
  let state: MachineState = snapshot();
  // The item shown at start: auto mode arms its hold; manual mode (the
  // player's start, Phase 13b) waits for the reader instead. A restored
  // choice screen waits for its pick, and a restored last item stays.
  armHold();

  function snapshot(): MachineState {
    const choice = pendingChoice === null ? null : choiceView(pendingChoice);
    const frontier = highestSeen < 0 ? 0 : Math.min(highestSeen + 1, count);
    // Play-all carries on from a route ending by itself, so the card there
    // is noise; the array end still earns it once no route around it is
    // left to play (Phase 69 item 8c), and so does any item where the story
    // ends (`nothingFollows`), whatever its route's `result`. A linear
    // manifest has nothing to find, so its all-seen card would only repeat
    // "the end".
    const ending =
      nothingFollows() ||
      (isEnding(cursor) &&
        !(
          settings.playAllRoutes &&
          (cursor !== count - 1 || whole() || playsOn())
        ));
    const endCard =
      choice === null &&
      ending &&
      (visited.size < count || decisions.length > 0)
        ? endCardView()
        : null;
    return Object.freeze({
      cursor,
      frontier,
      settled,
      skipping,
      transition,
      ...(choice === null ? {} : { choice }),
      ...(endCard === null ? {} : { endCard }),
      ...(skipPlaysVideo() ? { skipVideo: true as const } : {}),
      ...(skipping && !skipStopsAt(cursor) ? { passed: true as const } : {}),
      ...(segment === null ? {} : { segment: segmentView(segment) }),
      ...(linePart === null || linePart.parts.length < 2 || skipping
        ? {}
        : {
            part: Object.freeze({
              index: linePart.index,
              count: linePart.parts.length,
            }),
          }),
      ...(skipping && spanSkip ? { readAgain: true as const } : {}),
      ...(jumpShown === null ? {} : { jumped: jumpShown }),
    });
  }

  /** The state's view of the active segment `index` (`SegmentView`). */
  function segmentView(index: number): SegmentView {
    const visual = items[visualAt(cursor)];
    const total = visual.type === "video" ? (visual.segments?.length ?? 0) : 0;
    return Object.freeze({ index, count: total });
  }

  /**
   * The countdown before play-all answers the open choice: the reading time
   * of every word the screen draws plus comprehension time per row
   * (`choiceCountdownMs`, docs/plan.md Phase 20). Inside a skip burst there
   * is none.
   */
  function autoPickCountdownMs(held: { resumeSkip: boolean }): number {
    if (held.resumeSkip || pendingChoice === null) return 0;
    const view = choiceView(pendingChoice);
    return (
      timeScale *
      choiceCountdownMs(
        choiceScreenText(view, view.autoPick),
        choiceRowCount(view),
        settings,
      )
    );
  }

  /**
   * Puts a play-all auto-pick on the open choice of `decisionIndex`, its
   * countdown armed; false when every route has already played.
   */
  function startAutoPick(
    decisionIndex: number,
    back: Frame | null,
    resumeSkip: boolean,
  ): boolean {
    const toRoute = nextAutoRoute(decisions[decisionIndex]);
    if (toRoute < 0) return false;
    autoPick = {
      decision: decisionIndex,
      toRoute,
      back,
      picked: false,
      resumeSkip,
      ms: 0,
      armId: 0,
    };
    armAutoPick();
    return true;
  }

  /**
   * Play-all takes over the choice on screen when it is a live one — opened
   * by reading or a reload, not walked onto by the wheel — as when the
   * setting is turned on over it or a reload lands on it; true when it did.
   */
  function autoPickLiveChoice(): boolean {
    if (!settings.playAllRoutes || pendingChoice === null) return false;
    if (pendingChoice.walk !== undefined) return false;
    return startAutoPick(pendingChoice.decision, null, false);
  }

  /** Arms the current auto-pick phase from now; nothing arms while paused. */
  function armAutoPick(): void {
    if (autoPick === null) return;
    if (autoPickTimer !== null) scheduler.cancel(autoPickTimer);
    autoPickTimer = null;
    if (!autoPick.picked) {
      autoPick.ms = autoPickCountdownMs(autoPick);
      if (autoPick.ms === 0) autoPick.picked = true;
    }
    if (autoPick.picked) autoPick.ms = AUTO_PICK_SHOW_MS;
    autoPickArms += 1;
    autoPick.armId = autoPickArms;
    if (!paused)
      autoPickTimer = scheduler.schedule(autoPickElapsed, autoPick.ms);
  }

  function autoPickElapsed(): void {
    autoPickTimer = null;
    if (autoPick === null) return;
    if (!autoPick.picked) {
      autoPick.picked = true;
      armAutoPick();
      emit();
      return;
    }
    finishAutoPick(true);
  }

  /**
   * Answers the open choice with the auto-pick's route. When the phases
   * ELAPSED (`elapsed`) with skip on — a burst the choice carried on
   * through, or Tab on the choice — the burst runs on from the route
   * entered: play-all with skip-all is the no-interaction path. Space ends
   * it early and leaves skip off.
   */
  function finishAutoPick(elapsed: boolean): void {
    if (autoPick === null) return;
    const held = autoPick;
    cancelAutoPick();
    leaveChoice();
    closeFramesFor(held.decision);
    if (!elapsed) skipArmed = false; // Space stops skip, as everywhere
    enterRoute(decisions[held.decision], held.toRoute, "read");
    settleArm();
  }

  /**
   * After an answer (docs/plan.md Phase 43): an arm the answer's first item
   * did not take (`showItem`) waits on a choice the answer opened, or —
   * nothing shown and no choice, the story ended — turns off.
   */
  function settleArm(): void {
    if (skipArmed && pendingChoice === null) skipArmed = false;
    reportSkip();
  }

  /** Drops the auto-pick; the choice it was on stays open. */
  function cancelAutoPick(): void {
    if (autoPickTimer !== null) scheduler.cancel(autoPickTimer);
    autoPickTimer = null;
    autoPick = null;
  }

  /** The label of the route a re-offer came back from, as drawn. */
  function backLabel(back: Frame | null): string | undefined {
    if (back === null) return undefined;
    const decision = decisions[back.decision];
    return labelOf(decision, decision.routes[back.route]);
  }

  /**
   * How far the pass is with the routes of a choice some later decision
   * tests, `toRoute` the next; null at any other choice.
   */
  function wholeView(
    decision: ResolvedDecision,
    toRoute: number,
  ): WholeRoutesView | null {
    if (!whole() || reachOf().reachEnd(decision.index) < 0) return null;
    return Object.freeze({
      ...routesRead(decision),
      label: labelOf(decision, decision.routes[toRoute]),
    });
  }

  /** How many routes of `decision` this pass has read, of those it reads. */
  function routesRead({ index, routes }: ResolvedDecision): {
    read: number;
    count: number;
  } {
    let read = 0;
    let count = 0;
    routes.forEach((route, at) => {
      if (route.filler === true) return;
      count += 1;
      if (isPassPlayed(index, at)) read += 1;
    });
    return { read, count };
  }

  /** The overlay content for the open choice: prompt, routes, return offer. */
  function choiceView(pending: PendingChoice): ChoiceView {
    const decision = decisions[pending.decision];
    const routes: ChoiceRoute[] = decision.routes.map((route, index) =>
      Object.freeze({
        routeIdx: index,
        id: route.id,
        label: labelOf(decision, route),
        seen: isPlayed(decision.index, index),
        ...(typeof route.picture === "string"
          ? { picture: route.picture }
          : {}),
      }),
    );
    const held = autoPick?.decision === pending.decision ? autoPick : null;
    const wholeRoutes = held && wholeView(decision, held.toRoute);
    const auto: AutoPickView | null =
      held === null
        ? null
        : Object.freeze({
            routeIdx: held.toRoute,
            picked: held.picked,
            ms: held.ms,
            armId: held.armId,
            ...(held.back === null
              ? {}
              : { backFromLabel: backLabel(held.back) }),
            ...(wholeRoutes === null ? {} : { whole: wholeRoutes }),
          });
    const walk = pending.walk ?? -1;
    const view = {
      decisionId: decision.id,
      prompt: promptOf(decision),
      routes,
      ...(pending.continueOption ? { continueOption: true } : {}),
      ...(auto === null ? {} : { autoPick: auto }),
      ...(walk >= 0 ? { walkRoute: walk } : {}),
    };
    return Object.freeze(view);
  }

  function emit(): void {
    state = snapshot();
    for (const listener of [...listeners]) listener(state);
    reportSkip();
  }

  function cancelTimer(): void {
    if (timer !== null) {
      scheduler.cancel(timer);
      timer = null;
    }
  }

  /** The delay the current timer must cover, under the present settings. */
  function currentDelayMs(): number {
    if (skipping) {
      // Skip mode paces by pictures (docs/plan.md Phase 18): a `text` item
      // takes zero time (its caption is hidden while skipping), so a chain of
      // lines over one picture costs that picture's dwell alone; so does
      // what shows no picture of its own (`skipStopsAt`). A media item takes
      // one fixed `settings.skipDwellMs`. Media never gates and never plays
      // to completion; the machine only times (docs/content-format.md,
      // "Timing"). A video's dwell is
      // clamped to its own gate, so a short clip is not shown longer than
      // the content describes. The `minPlaySeconds` floor NEVER enters here:
      // a reader in skip mode chose speed, and manual advance and skip stay
      // immediate — the floor exists so AUTO play sees the video (Phase 15).
      // `skipPlaysVideos` (docs/plan.md Phase 18) lifts the clamp for a
      // video: it plays its whole plan — range, passes or `holdSeconds` —
      // timed by the same bound forward play below the edge uses, so a clip
      // that cannot play never stalls the burst. A chain head plays its plan
      // on the head; the chain's lines then take zero time like any other
      // line, so the burst moves on as soon as the plan has played (the
      // lines' captions were hidden under it anyway).
      const item = items[cursor];
      if (!skipStopsAt(cursor)) return 0;
      if (item.type === "video") {
        if (skipPlaysVideo()) return videoGateMs(item);
        return Math.min(settings.skipDwellMs, videoGateMs(item));
      }
      return settings.skipDwellMs;
    }
    // A timed item's own time, in auto-forward as in manual reading: no
    // text hold, no chain, no voice (docs/content-format.md, "Timing").
    const timed = moveOnMs(items[cursor]);
    if (timed !== null) return timed;
    const shown = words?.itemText(cursor);
    let length: number | undefined;
    if (linePart !== null) {
      // A line in parts (docs/content-format.md, "Timing"): a timed part
      // waits its seconds, whatever the mode; any other part holds for the
      // text no hold before it counted, and only the last holds for the
      // media, the chain's floor and the voice, which started with the
      // first part.
      const { parts, index } = linePart;
      const { wait } = parts[index];
      if (typeof wait === "number") return wait * 1000;
      length = heldLength(parts, index);
      if (index < parts.length - 1) {
        return timeScale * lengthHoldMs(length, settings, shown?.factor ?? 1);
      }
    }
    // An active segment meets the media gate (docs/plan.md Phase 49): its
    // loop reports no passes, so the item holds on its text hold alone, as
    // a video under a chain does.
    return Math.max(
      itemHoldMs(
        items[cursor],
        settings,
        nextIsText(cursor) || segment !== null,
        shown === undefined && length === undefined
          ? undefined
          : {
              text: shown?.text ?? items[cursor].text,
              factor: shown?.factor ?? 1,
              ...(length === undefined ? {} : { length }),
            },
        timeScale,
      ),
      chainExitFloorMs(),
      voiceHoldMs(linePart === null ? timerArmedAt : itemShownAt),
    );
  }

  /**
   * How long the voice line of the item under the cursor lasts, in ms,
   * while the reader hears voices (`setVoiceAudible`); 0 otherwise, or
   * when the item has no voice or its track is unknown.
   */
  function voiceHoldMs(since = timerArmedAt): number {
    if (!voiceAudible) return 0;
    // A spoken line's hold is a time, measured here from when the item's
    // timer was armed, as the delay is.
    const spoken =
      spokenHold !== null && spokenHold.index === cursor
        ? spokenHold.until - timerArmedAt
        : 0;
    const track = voiceAt(cursor)?.track;
    if (track === undefined) return spoken;
    // The line started at `since`: a line in parts started it with its
    // first part, so a later part holds for what is left of it.
    return Math.max(
      spoken,
      (track.durationSeconds - (track.startSeconds ?? 0)) * 1000 -
        (timerArmedAt - since),
    );
  }

  /**
   * Whether a skip burst shows item `index` for a dwell, rather than passing
   * it in no time: a picture, or a line with sprites of its own over the
   * picture. A plain line shows no new picture. A timed item of no time
   * (`moveOn: 0`) is never on screen in reading either, and of a run of
   * timed items, a flip-book, one picture shows (`timedShown`). A blank item
   * shows nothing (`SkipStage.blank`).
   */
  function skipStopsAt(index: number): boolean {
    const item = items[index];
    if (item === undefined) return false;
    if (item.type === "text") return hasOverLayers(item);
    if (timedAt[index] && (item.moveOn === 0 || timedShown)) return false;
    return skipStage?.blank(index) !== true;
  }

  /**
   * Whether skip mode is playing the video on screen (`skipPlaysVideos`,
   * docs/plan.md Phase 18): skipping, the setting on, and the visual under
   * the cursor a video — the video item itself or a line of its text chain.
   * The snapshot's `skipVideo` flag, and what makes Space abort the video
   * and keep the burst going rather than stop it.
   */
  function skipPlaysVideo(): boolean {
    if (!skipping || !settings.skipPlaysVideos || count === 0) return false;
    if (timedAt[cursor]) return false; // a timed item shows one still
    return items[visualAt(cursor)]?.type === "video";
  }

  function onTimerElapsed(): void {
    timer = null;
    // `skipping` can only have changed through a re-arm, so dispatching
    // here matches the mode the timer was armed under.
    if (!skipping) onHoldElapsed();
    else if (!waitForPicture()) runSkip();
  }

  /**
   * Skip's dwell is over but the picture is still on its way
   * (`SkipStage.coming`): waits for `skipPainted`, or for what is left of
   * `SKIP_PICTURE_WAIT_MS`. False when there is nothing to wait for.
   */
  function waitForPicture(): boolean {
    if (skipStage?.coming() !== true || !skipStopsAt(cursor)) return false;
    const left = SKIP_PICTURE_WAIT_MS - (Date.now() - itemShownAt);
    if (left <= 0) return false;
    timer = scheduler.schedule(onTimerElapsed, left);
    return true;
  }

  /**
   * One skip step, then at once every further step that a zero-time `text`
   * item asks for (`zeroStepDue`), until the burst reaches an item with a
   * real dwell, stops, or is paused. A loop, not recursion or 0 ms timers:
   * a long chain costs no stack and no timer clamping.
   */
  function runSkip(): void {
    skipStepping = true;
    try {
      do {
        zeroStepDue = false;
        skipTick();
      } while (zeroStepDue && skipping && !paused && !destroyed);
    } finally {
      skipStepping = false;
      zeroStepDue = false;
    }
  }

  /**
   * Arms the current item's wait, measured from `anchor` (default now): the
   * timer covers only what is left of the delay after `anchor`, at least
   * the next tick.
   */
  function armTimer(anchor = Date.now()): void {
    cancelTimer();
    if (destroyed || count === 0) return;
    // Manual mode arms no hold — the reader advances by pressing; skip's
    // dwell is the reader's own command and runs in both modes, and the
    // help screen's pause arms nothing until resume() (Phase 13b). A timed
    // item's clock runs in manual mode too (`clockRuns`).
    if (paused || (!skipping && !autoAdvance && !clockRuns())) return;
    timerArmedAt = anchor;
    const whole = currentDelayMs();
    const delay = Math.max(0, whole - (Date.now() - anchor));
    // A picture's dwell already spent (its drawing took that long) is still
    // the timer's, which waits until it has been painted.
    if (skipping && whole === 0 && skipStepping) {
      zeroStepDue = true; // `runSkip()` takes the next step at once
      return;
    }
    timer = scheduler.schedule(onTimerElapsed, delay);
  }

  /**
   * Whether the item under the cursor is a timed one playing its time
   * (`moveOn`): unsettled, with no choice open. Its clock runs whatever
   * the mode, and it moves on by itself as Space would.
   */
  function clockRuns(): boolean {
    return (
      (timedAt[cursor] === true || partMovesOn()) &&
      !settled &&
      pendingChoice === null
    );
  }

  /**
   * Whether the part of the line on screen moves on by itself (docs/plan.md
   * Phase 66 item 6): a timed part (`{w=N}`, `{p=N}`), or the last part of
   * a `{nw}` line. Its clock runs whatever the mode, as a timed item's.
   */
  function partMovesOn(): boolean {
    return linePart !== null && linePart.parts[linePart.index].wait !== "key";
  }

  /**
   * The parts reading on shows item `index`'s line in (`linePart`), or null
   * when it shows whole and waits: no text, or one part waiting for a key.
   */
  function partsAt(index: number): {
    parts: readonly TextPart[];
    index: number;
  } | null {
    const text =
      words === null ? items[index]?.text : words.itemText(index).text;
    if (typeof text !== "string" || text === "") return null;
    const parts = textParts(text);
    return parts.length > 1 || parts[0].wait !== "key"
      ? { parts, index: 0 }
      : null;
  }

  /**
   * Shows part `index` of the line on screen (`MachineState.part`): a state
   * change, not an arrival, as a segment step is: the cursor, seen set,
   * transition, arrival and sound stay. Its own wait arms from now.
   */
  function showPart(index: number): void {
    if (linePart === null) return;
    linePart = { parts: linePart.parts, index };
    partShownAt = Date.now();
    armTimer();
    emit();
  }

  /**
   * One step of a line that moves on by itself, as Space or its clock makes
   * it: the next part, or from the last the step on from the line.
   */
  function stepPart(): void {
    if (linePart !== null && linePart.index < linePart.parts.length - 1) {
      showPart(linePart.index + 1);
      return;
    }
    settled = true;
    cancelTimer();
    moveForward();
  }

  /**
   * Re-times the pending timer for a change to what the current item's
   * delay is made of (`setSettings`, `setVoiceAudible`). Only a live
   * auto-advance or skip dwell is re-timed; an item with no pending timer
   * (manual mode, an open choice, a completed item with nothing after it,
   * or one waiting on a video's `ended`) owns none to re-arm. The new delay
   * is measured from when this item's timer was armed, so the time already
   * shown counts toward the new total.
   */
  function retime(): void {
    if (timer === null) return;
    const remainingMs = Math.max(
      0,
      currentDelayMs() - (Date.now() - timerArmedAt),
    );
    cancelTimer();
    timer = scheduler.schedule(onTimerElapsed, remainingMs);
  }

  /**
   * `armTimer()` for the item under the cursor whether or not it is settled
   * (docs/plan.md Phase 43): under auto-forward a settled item — a resume
   * landing, or the item Space stopped a skip burst on — moves on like any
   * other once its hold has passed. Two waits stay: an open choice (it
   * waits for its answer; play-all's auto-pick is its own timer) and a
   * settled item where the story ends (`nothingFollows`).
   */
  function armHold(anchor?: number): void {
    if (settled && (pendingChoice !== null || nothingFollows())) return;
    armTimer(anchor);
  }

  /**
   * Whether the story ends on the item under the cursor: no decision fires
   * on it and no open route ends on it, and it is the last item or the last
   * item of a route that is no longer open — where a pure choice's close
   * ended the story, its menu region running to the last item
   * (`closeIfPureAndComplete`). A step on from such a route end would fall
   * into the next route's items, which the format never does: a route's
   * items are reached only through its decision. So every forward step
   * (Space, the hold, skip's dwell) stops there as at the last item, the
   * end card shows there as at the last item, and `u` counts nothing there
   * as Space's next read (`continuation`). So does the item where the whole
   * story is over (`following.over`), and one whose choice closed unshown
   * with nothing after it (`overAt`).
   */
  function nothingFollows(): boolean {
    if (pendingChoice === null)
      if (following.over === cursor || overAt === arrival.number) return true;
    if (relevantDecision(cursor) >= 0 || atRouteEnd()) return false;
    if (cursor < count - 1 && !routeEnds.has(cursor)) return false;
    // Whole routes may go back from here, or on from elsewhere.
    return working || !whole() || peek().kind === "over";
  }

  /**
   * True when the item after `index` is `text`. The two then form a chain
   * that advances on text holds alone: loop completion and the video `ended`
   * event gate nothing while it lasts (docs/content-format.md, "Timing").
   * A picture that does not carry on (`carries: false`) starts no chain:
   * the line after it shows another picture, so it keeps its own timing.
   */
  function nextIsText(index: number): boolean {
    const item = items[index];
    if (item !== undefined && item.type !== "text" && item.carries === false)
      return false;
    return items[index + 1]?.type === "text";
  }

  /**
   * The `minPlaySeconds` chain-exit floor still owed (docs/plan.md Phase 15),
   * in ms measured from when the current timer was armed — the same anchor
   * `setSettings()` re-arms against, so elapsed time always counts toward the
   * floor and a settings change can neither reset nor shorten it twice. The
   * floor exists only when the item under the cursor is the LAST of a video's
   * text chain: a `text` item whose next item is not `text`, whose chain head
   * (the nearest earlier media item) is a video with the field. A floor
   * already owed nothing — the chain started long enough ago — is 0, and the
   * hold is exactly what it was before the field existed.
   */
  function chainExitFloorMs(): number {
    if (chainHeadAt === null) return 0;
    const item = items[cursor];
    if (item?.type !== "text" || nextIsText(cursor)) return 0;
    const head = items[visualAt(cursor)];
    if (head.type !== "video" || head.minPlaySeconds === undefined) return 0;
    return Math.max(
      0,
      head.minPlaySeconds * 1000 - (timerArmedAt - chainHeadAt),
    );
  }

  /**
   * The chain-head instant for arriving at `index` (Phase 15): a media item
   * that starts a text chain stamps the chain's start; leaving any chain
   * clears it; a `text` item entered by a plain forward step KEEPS the
   * chain's existing start. Any other arrival at a `text` item — wheel,
   * `goTo()`, an `e` landing, a route entry — re-bases to now: the machine-time
   * of the original chain start is unknowable across re-entry, and a fresh
   * measurement may only wait LONGER than the original floor, never
   * shorter — acceptable and documented (the floor concerns forward auto
   * play).
   */
  function chainHeadMarkFor(index: number, keepsChain: boolean): number | null {
    if (items[index]?.type === "text") {
      return keepsChain ? chainHeadAt : Date.now();
    }
    return nextIsText(index) ? Date.now() : null;
  }

  /**
   * Fresh view of the item under the cursor; `inParts` (reading on, no
   * skip) shows its line in parts from the first (`linePart`), any other
   * view shows it whole.
   */
  function beginItem(inParts = false): void {
    settled = false;
    holdElapsed = false;
    endedCount = 0; // every cursor change starts the video's loops afresh
    segment = null; // and plays the item's own range, no segment active
    linePart = inParts ? partsAt(cursor) : null;
    itemShownAt = Date.now();
    partShownAt = itemShownAt;
    timedShownMs = null; // a menu's pause of another item's clock
    armTimer();
  }

  /** The marking rule: shown now, so seen from now on. */
  function markShown(index: number): void {
    if (!visited.has(index)) {
      sound?.seen(index);
      pictures?.seen(index);
      visited.add(index);
      seenLog.push(index);
    }
    if (index > highestSeen) highestSeen = index;
    if (whole()) reads.add(index, following.reading);
    else if (parked !== null) {
      const { record } = parked;
      const read = createReadRuns(record.reads);
      read.add(index, record.reading);
      parked = { ...parked, record: { ...record, reads: read.list() } };
    }
  }

  /** A new arrival of `kind` (`Machine.arrival`). */
  function arrive(kind: ArrivalKind): void {
    arrival = Object.freeze({ kind, number: arrival.number + 1 });
  }

  /**
   * Records the route last picked at a decision (header, "Timeline"); -1
   * forgets it.
   */
  function setLastPick(decisionIndex: number, routeIdx: number): void {
    const known = lastPick.get(decisionIndex) ?? -1;
    if (working && !picksBefore.has(decisionIndex))
      picksBefore.set(decisionIndex, known);
    noteUndo(lastPick, decisionIndex);
    if (routeIdx < 0) lastPick.delete(decisionIndex);
    else lastPick.set(decisionIndex, routeIdx);
    sound?.invalidate();
    pictures?.invalidate();
  }

  /**
   * The item before item `index` on the wheel's path back, or -1. A choice
   * screen on the way stands over an item, and its step back is that item.
   */
  function itemBefore(index: number): number {
    let screen = stepBack(itemScreen(index));
    if (screen?.kind === "choice") screen = stepBack(screen);
    return screen?.kind === "item" ? screen.index : -1;
  }

  /**
   * Index of the item whose visual the renderer draws at item `index`
   * (`Machine.visualIndexAt`): a media item's own; for a `text` item the
   * nearest media item at or before it on the wheel's path back
   * (`itemBefore`), through the route last picked at each decision (with
   * none known, the wheel's own choice), so the line at a join shows the
   * picture the reader's route left on screen (docs/content-format.md,
   * "Text items"). A picture that does not carry on (`carries: false`) is
   * passed over, unless the path holds no other picture before the line:
   * then the nearest media item stands, flagged or not. Without decisions
   * the path is the array order (`visualIndexFor`), which is also the
   * answer when the path holds no media item.
   */
  function visualAt(index: number): number {
    if (items[index]?.type !== "text" || decisions.length === 0)
      return visualIndexFor(items, index);
    const [carried, any] = picturesLookup().at(index);
    if (carried >= 0) return carried;
    return any >= 0 ? any : visualIndexFor(items, index);
  }

  /**
   * The lookup along the wheel's path back that `visualAt` and `layersAt`
   * read: the nearest picture that carries on, the nearest picture, and
   * the nearest picture or text item with `layers`.
   */
  function picturesLookup(): PathLookup {
    pictures ??= createPathLookup(
      count,
      {
        linear: linearBack,
        back: itemBefore,
      },
      [
        (at) => carriesOn(items, at),
        (at) => items[at].type !== "text",
        (at) => items[at].type !== "text" || hasOverLayers(items[at]),
      ],
    );
    return pictures;
  }

  /**
   * The text item whose `layers` item `index` shows over its picture
   * (`Machine.layersIndexAt`): the nearest picture or text item with
   * `layers` at or before it on the wheel's path back, when that is such
   * a text item; else -1. Without decisions the path is the array order
   * (`layersIndexFor`).
   */
  function layersAt(index: number): number {
    if (items[index]?.type !== "text") return -1;
    if (decisions.length === 0) return layersIndexFor(items, index);
    const stop = picturesLookup().at(index)[2];
    return stop >= 0 && items[stop].type === "text" ? stop : -1;
  }

  /**
   * Whether the step back from item `index` is always `index - 1`
   * (`backwardOf`): no route starts there, nothing joins into it, and the
   * step forward from `index - 1` lands on it.
   */
  function linearBack(index: number): boolean {
    const frame = innermost[index];
    if (
      frame !== null &&
      decisions[frame.decision].routes[frame.route].startIndex === index &&
      !strays.has(strayKey({ frame }))
    )
      return false;
    if (joinsTo(index).length > 0 || passesInto(index).length > 0) return false;
    const step = forwardOf(itemScreen(index - 1));
    return step?.kind === "item" && step.index === index;
  }

  /**
   * Item `index`'s recorded voice line in the language shown
   * (`MachineWords.voice`), else its own `audio.voice`; null for none.
   */
  function voiceAt(
    index: number,
  ): { readonly id: string; readonly track: AudioTrack | undefined } | null {
    if (words?.voice !== undefined) return words.voice(index);
    const id = items[index]?.audio?.voice;
    return id === undefined ? null : { id, track: voiceTracks?.[id] };
  }

  /** The target sound at the cursor (`Machine.targetSound`). */
  function resolveSound(): TargetSound {
    audible ??= hasItemAudio(items);
    if (count === 0) return SILENCE;
    // A language file's recording may voice an item of a manifest
    // without audio.
    const voice = voiceAt(cursor)?.id ?? null;
    if (!audible) {
      return voice === null ? SILENCE : Object.freeze({ ...SILENCE, voice });
    }
    sound ??= createSoundResolver(items, {
      linear: linearBack,
      back: itemBefore,
    });
    const setters = sound.at(cursor);
    const visual = items[visualAt(cursor)];
    const own = visual.type === "video" ? visual.audio?.videoSound : undefined;
    return Object.freeze({
      music: musicOf(items, setters.music),
      ambience: ambienceOf(items, setters.ambience),
      voice,
      videoSound:
        own === undefined
          ? null
          : Object.freeze({ track: own.track, duck: own.duck ?? 1 }),
    });
  }

  /** The played-this-pass record now, frozen. */
  function passNow(): readonly RouteSet[] {
    if (passExport === null) passExport = routeSets(passPlayed);
    return passExport;
  }

  /** Puts a recorded played-this-pass record back (docs/plan.md Phase 22). */
  function restorePass(sets: readonly RouteSet[]): void {
    for (const decision of passPlayed.keys()) notePass(decision);
    for (const { decision } of sets) notePass(decision);
    passPlayed.clear();
    for (const set of sets) passPlayed.set(set.decision, new Set(set.routes));
    passExport = sets;
    if (hasBetween) {
      sound?.invalidate();
      pictures?.invalidate();
    }
  }

  /** Marks a route played: cumulatively and in this pass. */
  function markPlayed(decisionIndex: number, routeIdx: number): void {
    addTo(playedOf(decisionIndex), routeIdx);
    let set = passPlayed.get(decisionIndex);
    if (set === undefined || !set.has(routeIdx)) notePass(decisionIndex);
    if (set === undefined) {
      set = new Set<number>();
      passPlayed.set(decisionIndex, set);
    }
    if (!set.has(routeIdx)) {
      set.add(routeIdx);
      passExport = null;
      // The walk past a between-only span reads this pass's record
      // (`walkSkipsBetween`).
      if (hasBetween) {
        sound?.invalidate();
        pictures?.invalidate();
      }
    }
  }

  /**
   * A route entered afresh (`enterRoute`) plays the decisions it holds as
   * the first reading did (docs/plan.md Phase 63 item 8b): every decision
   * whose `after` item lies in the route's span, at any depth, spans
   * inside it included, counts as unplayed this pass again, as a walked-to
   * screen counts the decisions after it (`passAt`). Decisions of spans
   * the route goes on into keep theirs: a span's decisions are one
   * decision whichever route led in. A route going back with content
   * keeps its record while the decision it goes back to keeps its own
   * (`passAnchor`).
   */
  function forgetPassInside(route: ResolvedRoute): void {
    let changed = false;
    for (const [decisionIndex, routes] of passPlayed) {
      for (const routeIdx of [...routes]) {
        const anchor = passAnchor(decisionIndex, routeIdx);
        if (anchor < route.startIndex || anchor > route.endIndex) continue;
        notePass(decisionIndex);
        routes.delete(routeIdx);
        changed = true;
      }
      if (routes.size === 0) passPlayed.delete(decisionIndex);
    }
    if (!changed) return;
    passExport = null;
    if (hasBetween) {
      sound?.invalidate();
      pictures?.invalidate();
    }
  }

  /**
   * The item a route's played-this-pass record belongs to, for the rules
   * that forget the record of the decisions at or after an item
   * (`forgetPassInside`, `passAt`, `enterRoutesAround`): its decision's
   * `after` item, except for a route going back with content
   * (`returnTo` without `filler`, docs/plan.md Phase 64 item 3), whose
   * record belongs to the pass of the decision it goes back to, that
   * decision's `after` item. Entering again the route that held its
   * decision, which going back left unplayed, plays the decision afresh
   * but for that route: Play all routes then takes the decision's other
   * routes, never going back again in the same pass, so it cannot loop.
   * One the wheel walked back out of has not gone back yet: its record is
   * its own decision's.
   */
  function passAnchor(decisionIndex: number, routeIdx: number): number {
    const decision = decisions[decisionIndex];
    const route = decision.routes[routeIdx];
    if (
      route?.returnTo !== undefined &&
      route.filler !== true &&
      !(
        passBase !== null &&
        leftOpen.some((open) =>
          sameFrame(open, { decision: decisionIndex, route: routeIdx }),
        )
      )
    )
      return decisions[route.returnTo].afterIndex;
    return decision.afterIndex;
  }

  /** The routes of `sets` whose record belongs before item `index`. */
  function passBefore(
    sets: readonly RouteSet[],
    index: number,
    again: Frame | null = null,
    landed = false,
  ): Map<number, Set<number>> {
    const map = new Map<number, Set<number>>();
    // Of whole routes, what was read before the one being read stays read
    // (`recordAt`), and the routes of the decisions there with it.
    const before = createReadRuns(
      whole() ? recordAt(index, landed, again).reads : [],
    );
    const ahead = detoursAhead();
    for (const set of sets) {
      const { afterIndex, routes } = decisions[set.decision];
      const readBefore = (routeIdx: number) =>
        before.turnOf(afterIndex) >= 0 &&
        before.turnOf(routes[routeIdx]?.startIndex ?? -1) >= 0;
      // From a landing, a route further on is as unread as the items there;
      // what is left of a choice's is read by its tests (`partLeft`).
      const further = landed && whole() && reachOf().reachEnd(set.decision) < 0;
      const behind = (routeIdx: number) =>
        passAnchor(set.decision, routeIdx) < index &&
        !(further && routes[routeIdx].startIndex > index);
      const kept = set.routes.filter(
        (routeIdx) =>
          (behind(routeIdx) || readBefore(routeIdx)) &&
          !readAhead(ahead, set.decision, routeIdx),
      );
      if (kept.length > 0) map.set(set.decision, new Set(kept));
    }
    return map;
  }

  /** The detours the wheel went back out of, over the jumps into them. */
  function detoursAhead(): readonly FollowDetour[] {
    const now = new Set(following.detours.map(({ since }) => since));
    return following.jumps
      .slice(jumpsBehind)
      .flatMap(({ detours }) => detours)
      .filter(({ since }) => !now.has(since));
  }

  /** Whether a route was read in one of the detours `ahead`. */
  function readAhead(
    ahead: readonly FollowDetour[],
    decision: number,
    route: number,
  ): boolean {
    const read = reads.turnOf(decisions[decision].afterIndex);
    return ahead.some(
      (detour) =>
        read >= detour.since ||
        (detour.exit === undefined &&
          detour.decision === decision &&
          detour.route === route),
    );
  }

  /**
   * Records the item reading steps from onto item `index` (`cameFrom`),
   * where several ends join into it. The walk back reads it, so a change
   * redraws the target sound and picture.
   */
  function noteCameFrom(index: number): void {
    if (index === cursor || joinsTo(index).length < 2) return;
    if (cameFrom.get(index) === cursor) return;
    noteUndo(cameFrom, index);
    cameFrom.set(index, cursor);
    sound?.invalidate();
    pictures?.invalidate();
  }

  /**
   * Makes `index` the current item: record how it was reached, mark it shown,
   * restart its timing, and tell the listeners. Every reading route to an
   * item — forward advance, skip step, `choose()`, a join, `goTo()`, a
   * restore — comes through here, which is why showing and seeing are the
   * same moment (the header's marking rule), and why it ends any walk: the
   * played-this-pass record the walk rewound to is the reading's from here.
   * `kind` is the forward step's `advance` or any other route's `nav`
   * arrival (see `TransitionKind`); `arrives` is the arrival kind for the
   * sound (`ArrivalKind`), a different split. A wheel step or `e`
   * (`showScreen`) does not come through here.
   *
   * Skip armed on a choice (docs/plan.md Phase 43) is taken here: only an
   * answer can show an item while it is set (every other way off a choice
   * clears it first), so this is the answer's first item, and the burst
   * starts on it as a Tab pressed there would — or not at all when it has
   * nothing to run through (`skipCanStart`), which turns the mode off. One emit
   * carries the outcome, so the renderer never sees a half-started burst.
   */
  function showItem(
    index: number,
    kind: TransitionKind,
    arrives: ArrivalKind,
  ): void {
    if (working) {
      noteCameFrom(index);
      moveTo(index);
      landing = {
        kind: "item",
        index,
        flow: arrives === "skip" ? arrives : "read",
      };
      return;
    }
    const keepsChain = index === cursor + 1 && chainHeadAt !== null;
    if (arrives === "read" || arrives === "skip") noteCameFrom(index);
    cursor = index;
    jumpShown = jumpNext;
    jumpNext = null;
    transition = kind;
    arrive(arrives);
    chainHeadAt = chainHeadMarkFor(index, keepsChain);
    markShown(index);
    // Reading's frames say what it strayed into; a jump's say nothing new
    // (`goTo` keeps the stack as it is, the others open the item's own).
    if (arrives !== "jump") noteStrays(index);
    noteBetweenAt(index); // a landing outside a between span leaves it
    passBase = null;
    if (whole()) readOn();
    // Skip reveals nothing: a burst ends on the last item before what it
    // would, and at the end of the items, as `skipTick` has it.
    if (arrives === "skip" && whole())
      skipping &&= index < count - 1 && !skipWouldReveal();
    if (skipArmed && pendingChoice === null) {
      skipArmed = false;
      skipping = skipCanStart();
      timedShown = false;
      spanSkip = skipping && spanSkipArm;
    }
    spanSkipArm = false;
    // Only reading on shows a line in parts (docs/plan.md Phase 66 item 6).
    beginItem(arrives === "read" && !skipping);
    emit();
  }

  /** Whether an item is the `after` of a decision at its own level. */
  function decisionAt(index: number): number {
    const candidates = byAfter.get(index);
    if (candidates === undefined) return -1;
    const holder = holderIn(index);
    const level =
      holder === null
        ? -1
        : "frame" in holder
          ? holder.frame.decision
          : holder.ref.decision;
    return candidates.find((at) => decisions[at].parent === level) ?? -1;
  }

  /** Whether any item of a route has been seen. */
  function routeSeen(route: ResolvedRoute): boolean {
    for (let i = route.startIndex; i <= route.endIndex; i += 1) {
      if (visited.has(i)) return true;
    }
    return false;
  }

  /**
   * The route the walk takes forward through a decision (docs/plan.md
   * Phase 27): the last pick there, else — a following decision — the
   * route taking the pick at the decision it follows, else the longest
   * route (most items, manifest order on a tie) holding seen content; -1
   * when none does.
   */
  function pickFor(decision: ResolvedDecision): number {
    // By whole routes a test takes what the picks in force give.
    if (isAnswered(decision) && topDetour()?.decision !== decision.index) {
      const taken = followedRoute(decision) ?? -1;
      if (taken >= 0) return taken;
    }
    const known = lastPick.get(decision.index);
    if (known !== undefined) return known;
    // A following decision with no pick of its own: the route taking the
    // reader's pick at the decision it follows (docs/content-format.md,
    // "Branches").
    const taken = followedRoute(decision);
    if (taken !== undefined && taken >= 0) return taken;
    let best = -1;
    decision.routes.forEach((route, routeIdx) => {
      if (!routeSeen(route)) return;
      const span = route.endIndex - route.startIndex;
      const bestRoute = decision.routes[best];
      if (best < 0 || span > bestRoute.endIndex - bestRoute.startIndex)
        best = routeIdx;
    });
    return best;
  }

  /** A returning (not continuing, not ending) route. */
  function returns(route: ResolvedRoute): boolean {
    return !route.continuing && route.result === "return";
  }

  /**
   * Where the walk goes after the last item of route `routeIdx` of
   * `decisionIndex`: a continuing route, or a `continue` one, joins at
   * `continueAt` (story order, whatever play-all's flow does there); a
   * returning route leads back to the choice screen and on along the
   * continuing route; an ending route stops (null). A pure choice's routes,
   * whatever their `result`, all lead back to its choice screen and on past
   * the menu region, as the machine's flow closes past it once all have
   * played (the shape the Ren'Py converter writes for every menu). A
   * route before a between-only span goes into it, or past it as one
   * without `then` where reading on would skip it (`walkSkipsBetween`).
   * A route going back to an enclosing decision (`returnTo`) leads to that
   * decision's choice screen standing at the route's last item (drawn
   * over its `after` item, `drawnOf`), as reading's re-offer there
   * (`returnToChoice`), the walk going on from it
   * by the route last picked there, as from a choice screen over the
   * decision's `after` item.
   */
  function afterRouteEnd(
    decisionIndex: number,
    routeIdx: number,
  ): Screen | null {
    const decision = decisions[decisionIndex];
    const route = decision.routes[routeIdx];
    if (route.returnTo !== undefined)
      return {
        kind: "choice",
        decision: route.returnTo,
        next: pickFor(decisions[route.returnTo]),
        via: BACK_VIA,
        over: route.endIndex,
      };
    if (route.then !== undefined && !walkSkipsBetween(decision, routeIdx))
      return itemScreen(spanOf(route.then).startIndex);
    if (joinsAtContinue(route)) return passOn(decision, decision.continueAt);
    if (decision.continuingRoute >= 0 && !returns(route)) return null;
    return {
      kind: "choice",
      decision: decisionIndex,
      next: decision.continuingRoute,
      via: routeIdx,
    };
  }

  /**
   * Whether the walk steps from the end of route `routeIdx` of `decision`
   * past the between-only span its `then` names (docs/content-format.md,
   * "Branches", `between`): as reading on from that end would
   * (`skipsBetween`: every route of the decision played this pass, which
   * the walk rewinds), so a step back and forward keeps to the reading;
   * but never from the route the reader is inside the span from
   * (`betweenIn`), so a step back out of the span comes forward into it.
   */
  function walkSkipsBetween(
    decision: ResolvedDecision,
    routeIdx: number,
  ): boolean {
    const then = decision.routes[routeIdx].then;
    if (then === undefined || !betweenOf(decision, decision.routes[routeIdx]))
      return false;
    if (betweenMode !== "dynamic") return betweenMode === "skip";
    const inside = betweenIn.get(spanKey(then))?.frame;
    if (inside?.decision === decision.index && inside.route === routeIdx)
      return false;
    return nextAutoRoute(decision) < 0;
  }

  /**
   * Where the walk goes after the last item of shared span `ref`, as after
   * the end of a route of its decision with the span's `result`
   * (`afterRouteEnd`): `"continue"` joins at `continueAt`; `"return"`, and
   * any span of a pure choice, leads back to the choice screen, whose
   * `via` names the span (`viaEnd`); an `"ending"` one stops.
   */
  function afterSpanEnd(ref: SpanRef): Screen | null {
    const decision = decisions[ref.decision];
    const { result, then } = spanOf(ref);
    if (then !== undefined) return itemScreen(spanOf(then).startIndex);
    if (result === "continue" || lastRouteSpan(ref))
      return passOn(decision, decision.continueAt);
    if (decision.continuingRoute >= 0 && result !== "return") return null;
    return {
      kind: "choice",
      decision: ref.decision,
      next: decision.continuingRoute,
      via: decision.routes.length + ref.span,
    };
  }

  /**
   * Whether, under Play all routes, the end of span `ref` joins at its
   * decision's `continueAt` whatever its `result` (docs/plan.md Phase 61
   * item 13d): the route that led in (`leadInto`) lies inside the
   * decision's continuing route, which play-all plays last, so every route
   * has played when the span ends and play-all joins there (`autoResolve`).
   * The walk's static tables take both answers (`spanLeadMode`).
   */
  function lastRouteSpan(ref: SpanRef): boolean {
    if (!settings.playAllRoutes) return false;
    const decision = decisions[ref.decision];
    if (decision.continuingRoute < 0 || decision.continueAt < 0) return false;
    if (spanLeadMode !== "dynamic") return spanLeadMode === "inside";
    const lead = leadInto(ref);
    return (
      lead !== null && insideRoute(lead, ref.decision, decision.continuingRoute)
    );
  }

  /**
   * Whether route `frame` is route `routeIdx` of decision `outer` or lies
   * inside it: through the routes holding each decision, and through each
   * span holding one by the route that led into it (`leadInto`).
   */
  function insideRoute(frame: Frame, outer: number, routeIdx: number): boolean {
    let at: Frame | null = frame;
    for (let depth = 0; at !== null && depth <= 2 * decisions.length; ) {
      if (at.decision === outer) return at.route === routeIdx;
      const inner: ResolvedDecision = decisions[at.decision];
      if (inner.holderSpan >= 0)
        at = leadInto({ decision: inner.parent, span: inner.holderSpan });
      else {
        const holder = innermost[inner.afterIndex];
        at = holder?.decision === inner.parent ? holder : null;
      }
      depth += 1;
    }
    return false;
  }

  /**
   * The item under a choice screen reached from the end of `via`: a
   * route's index, or past them a shared span's (`afterSpanEnd`).
   */
  function viaEnd(decision: ResolvedDecision, via: number): number {
    const { routes } = decision;
    return via < routes.length
      ? routes[via].endIndex
      : decision.shared[via - routes.length].endIndex;
  }

  /**
   * Flow leaving a decision for item `target` (a join, or a pure choice's
   * fall-through): past the end of the route holding the decision it
   * leaves that route too (nested routes sharing an ending, as `join`).
   */
  function passOn(decision: ResolvedDecision, target: number): Screen | null {
    // Past the end of a span holding the decision it ends that span too.
    if (decision.holderSpan >= 0) {
      const ref = { decision: decision.parent, span: decision.holderSpan };
      if (target > spanOf(ref).endIndex) return afterSpanEnd(ref);
      return target >= 0 && target < count ? itemScreen(target) : null;
    }
    const holder = innermost[decision.afterIndex];
    // A holder is an enclosing decision; a malformed table whose route
    // holds its own `after` would loop, so only a parent counts.
    if (holder !== null && holder.decision === decision.parent) {
      const route = decisions[holder.decision].routes[holder.route];
      if (target > route.endIndex)
        return afterRouteEnd(holder.decision, holder.route);
    }
    return target >= 0 && target < count ? itemScreen(target) : null;
  }

  /**
   * The screen after `screen` in story order, or null at a stop. A choice
   * screen it reaches through an end other than the one its `via` names
   * (a nested join or close past the end of the route or span holding its
   * decision, `passOn`) stands over the item the step left (`over`), as
   * reading's re-offer there does: its route's or span's own end may never
   * have been read.
   */
  function forwardOf(screen: Screen): Screen | null {
    return overFrom(stepOf(screen), anchorOf(screen));
  }

  /**
   * `target`, a step from item `from`, standing over `from` when it is a
   * choice screen reached from an end other than its `via`'s (`forwardOf`).
   */
  function overFrom(target: Screen | null, from: number): Screen | null {
    // A route going back offers its screen over whichever end led there:
    // its own last item, or a nested end whose join or close passed it.
    if (target?.kind === "choice" && target.via === BACK_VIA)
      return target.over === from ? target : { ...target, over: from };
    if (target?.kind !== "choice" || target.over !== undefined) return target;
    if (target.via < 0) return target;
    if (viaEnd(decisions[target.decision], target.via) === from) return target;
    return { ...target, over: from };
  }

  /** `forwardOf` short of the item a choice screen stands over. */
  function stepOf(screen: Screen): Screen | null {
    if (screen.kind === "choice") {
      const decision = decisions[screen.decision];
      if (screen.next >= 0)
        return itemScreen(decision.routes[screen.next].startIndex);
      return passOn(decision, regionEnd(decision) + 1);
    }
    const index = screen.index;
    const fires = decisionAt(index);
    if (fires >= 0) {
      const decision = decisions[fires];
      if (passesFollowing(decision))
        return passOn(decision, decision.continueAt);
      const next = pickFor(decision);
      return next < 0
        ? null
        : { kind: "choice", decision: fires, next, via: -1 };
    }
    // The narrowest route or span holding the item: where its end leads (a
    // nested end leads on through the ends around it, `passOn`). One the
    // reader strayed into reads on past its end (`holderIn`).
    const holder = holderIn(index);
    if (holder !== null && "ref" in holder) {
      if (spanOf(holder.ref).endIndex === index)
        return afterSpanEnd(holder.ref);
    } else if (holder !== null) {
      const { frame } = holder;
      if (decisions[frame.decision].routes[frame.route].endIndex === index)
        return afterRouteEnd(frame.decision, frame.route);
    }
    return index + 1 < count ? itemScreen(index + 1) : null;
  }

  /**
   * The joins into each item: the route ends whose step lands on it (the
   * join of a continuing or `continue` route, nested shared endings
   * included), and the routes of pure choices whose fall-through does, each
   * with the decision and route it comes by. The walk back from that item
   * takes one of them (`backwardOf`). Static; built on first use.
   */
  function joinsTo(index: number): readonly Join[] {
    if (joinsInto === null) joinsInto = positionally(buildJoins);
    return joinsInto.get(index) ?? [];
  }

  /** The table `joinsTo` reads. */
  function buildJoins(): Map<number, Join[]> {
    const map = new Map<number, Join[]>();
    const add = (target: Screen | null, join: Join, depth = 0) => {
      // A choice screen standing over a nested end (`forwardOf`) passes
      // the step on: its own step forward joins as that end's. One a
      // route going back offers (`afterRouteEnd`, an outer route ending on
      // the same item) steps by the last pick there, which the static
      // table cannot hold: no join.
      if (target?.kind === "choice" && goesBackTo(target)) return;
      if (target?.kind === "choice" && target.over !== undefined) {
        if (depth <= decisions.length)
          add(forwardOf(target), { ...join, from: target }, depth + 1);
        return;
      }
      if (target?.kind !== "item") return;
      const list = map.get(target.index) ?? [];
      list.push(join);
      map.set(target.index, list);
    };
    for (const decision of decisions) {
      decision.routes.forEach((route, routeIdx) => {
        // A route going back to an enclosing decision steps onto that
        // decision's choice screen, never into an item: the walk back from
        // the item past that screen comes by the decision's own routes.
        if (route.returnTo !== undefined) return;
        const by = { decision: decision.index, route: routeIdx };
        const end = itemScreen(route.endIndex);
        if (decisionAt(route.endIndex) < 0) {
          add(forwardOf(end), { from: end, ...by });
          // A nested route or span ending on the same item steps first,
          // unless the reader strayed into it (`holderIn`): then this
          // route's own end does (`backwardOf` keeps the one that holds).
          add(
            overFrom(afterRouteEnd(decision.index, routeIdx), route.endIndex),
            {
              from: end,
              ...by,
            },
          );
        }
        if (
          decision.continuingRoute < 0 &&
          (route.then === undefined || betweenOf(decision, route))
        ) {
          const past: Screen = {
            kind: "choice",
            decision: decision.index,
            next: -1,
            via: routeIdx,
          };
          add(forwardOf(past), { from: past, ...by });
        }
      });
      // A shared span's end joins for each route leading into it (its
      // `then`), and so does a pure choice's screen past its region
      // reached from the span.
      decision.shared.forEach((span, at) => {
        const end = itemScreen(span.endIndex);
        const ref = { decision: decision.index, span: at };
        const past: Screen = {
          kind: "choice",
          decision: decision.index,
          next: -1,
          via: decision.routes.length + at,
        };
        for (const lead of leads[decision.index][at]) {
          // The step off the end item: a nested route or span ending on
          // it too steps first (`forwardOf`), as at a route's end.
          add(forwardOf(end), { from: end, ...lead, span: ref });
          add(overFrom(afterSpanEnd(ref), span.endIndex), {
            from: end,
            ...lead,
            span: ref,
          });
          if (decision.continuingRoute < 0 && span.then === undefined)
            add(forwardOf(past), { from: past, ...lead, span: ref });
          // Under Play all routes the end of the last span of a chain may
          // close a pure choice on the way out first (`spanReturn`): its
          // screen past its region, over the item the end was reached
          // from (`spanEndsFrom`), steps on.
          if (settings.playAllRoutes && span.then === undefined)
            for (const close of returnCloses(lead, ref, new Set()))
              for (const from of spanEndsFrom(ref)) {
                const over: Screen = { ...close, over: from };
                add(forwardOf(over), { from: over, ...lead, span: ref });
              }
        }
      });
    }
    return map;
  }

  /**
   * The items whose step forward ends shared span `ref` (its result acts):
   * its last item, and each end inside it of a nested route or span whose
   * join or close passes the span's end (`passOn`), through the screens of
   * pure choices closing on the way (standing over that end).
   */
  function spanEndsFrom(ref: SpanRef): number[] {
    const span = spanOf(ref);
    const ending = (from: number): string =>
      screenKey(overFrom(afterSpanEnd(ref), from) ?? itemScreen(-1));
    const found = [span.endIndex];
    for (const inner of decisions) {
      if (
        inner.afterIndex < span.startIndex ||
        inner.afterIndex > span.endIndex
      )
        continue;
      const ends = [...inner.routes, ...inner.shared].map((r) => r.endIndex);
      for (const end of ends) {
        if (end >= span.endIndex || found.includes(end)) continue;
        let step = forwardOf(itemScreen(end));
        for (let depth = 0; step !== null && depth <= decisions.length; ) {
          if (screenKey(step) === ending(end)) {
            found.push(end);
            break;
          }
          if (step.kind !== "choice" || step.next >= 0) break;
          if (anchorOf(step) !== end) break;
          step = forwardOf(step);
          depth += 1;
        }
      }
    }
    return found;
  }

  /**
   * The pure choices the end of span `ref`, entered from route `lead`, may
   * close under Play all routes (`spanReturn`), each as its screen past its
   * menu region (`via` the route the walk out came by): from the lead's
   * decision outwards, short of the span's own, the first pure choice
   * whose fall-through lies inside the route holding it, on each way out
   * (through a span, every route leading into it, as `ledFrom` takes the
   * one that did). `visiting` stops a loop.
   */
  function returnCloses(
    lead: Frame,
    ref: SpanRef,
    visiting: Set<string>,
  ): ChoiceScreen[] {
    const found: ChoiceScreen[] = [];
    let at = lead.decision;
    let via = lead.route;
    for (
      let depth = 0;
      at !== ref.decision && at >= 0 && depth <= 2 * decisions.length;
      depth += 1
    ) {
      const decision = decisions[at];
      if (decision.continuingRoute < 0 && closesInside(decision)) {
        found.push({ kind: "choice", decision: at, next: -1, via });
        break;
      }
      if (decision.holderSpan >= 0) {
        const holder = { decision: decision.parent, span: decision.holderSpan };
        const key = spanKey(holder);
        if (visiting.has(key)) break;
        visiting.add(key);
        for (const outer of leads[holder.decision][holder.span])
          if (outer.decision !== at)
            found.push(...returnCloses(outer, ref, visiting));
        break;
      }
      const holder = innermost[decision.afterIndex];
      if (holder === null || holder.decision !== decision.parent) break;
      at = holder.decision;
      via = holder.route;
    }
    return found;
  }

  /**
   * The following decisions whose pass (no route taking the pick at the
   * decision they follow) steps into item `index` from their `after` item:
   * the walk's step forward (`forwardOf`), so its step back too. Static,
   * like `joinsTo`; whether a decision passes now is `passesFollowing`.
   */
  function passesInto(index: number): readonly ResolvedDecision[] {
    if (passesTo === null) passesTo = positionally(buildPasses);
    return passesTo.get(index) ?? [];
  }

  /** The table `passesInto` reads. */
  function buildPasses(): Map<number, ResolvedDecision[]> {
    const map = new Map<number, ResolvedDecision[]>();
    for (const decision of decisions) {
      if (!takesPass(decision.takes)) continue;
      if (decisionAt(decision.afterIndex) !== decision.index) continue;
      const target = passOn(decision, decision.continueAt);
      if (target?.kind !== "item") continue;
      const list = map.get(target.index) ?? [];
      list.push(decision);
      map.set(target.index, list);
    }
    return map;
  }

  /** Whether a choice screen is one a route going back offers (`BACK_VIA`). */
  function goesBackTo(screen: ChoiceScreen): boolean {
    return screen.via === BACK_VIA;
  }

  /**
   * The item a screen stands on in the walk: a choice screen's is the end
   * that led to it (`via`, `over`), or its decision's `after` item. The
   * item drawn under a choice screen may differ (`drawnOf`).
   */
  function anchorOf(screen: Screen): number {
    if (screen.kind === "item") return screen.index;
    if (screen.over !== undefined) return screen.over;
    const decision = decisions[screen.decision];
    return screen.via >= 0 ? viaEnd(decision, screen.via) : decision.afterIndex;
  }

  /**
   * The item drawn under a screen, the cursor while it is on show: its
   * anchor (`anchorOf`), except that a choice offered again at the end of
   * a `"return"` route, its own (`via` that route) or one going back to it
   * (`returnTo`, `BACK_VIA`), is drawn as when the reader first came to
   * it, over its decision's `after` item (docs/plan.md Phase 63 item 12b),
   * as is one offered again at the end of a shared span of the decision
   * whose `result` is `"return"` (`via` past the routes; item 12c). The
   * walk still stands at the end that led there, so a notch back returns
   * into the route or span. Re-offers after an `"ending"` route or span, a
   * `"continue"` route under Play all routes, a between-only span, and an
   * inner decision offered again from an enclosing decision's span's end
   * (`spanReturn`, `via` -1) stay over that end.
   */
  function drawnOf(screen: Screen): number {
    if (screen.kind === "item") return screen.index;
    const decision = decisions[screen.decision];
    if (goesBackTo(screen)) return decision.afterIndex;
    const { routes, shared } = decision;
    if (screen.via >= 0 && screen.via < routes.length) {
      if (returns(routes[screen.via])) return decision.afterIndex;
    } else if (screen.via >= routes.length) {
      const span = shared[screen.via - routes.length];
      if (span.result === "return" && !span.between) return decision.afterIndex;
    }
    return anchorOf(screen);
  }

  /**
   * Whether a join is the way the reader last came (docs/plan.md Phase
   * 39): its route is the last pick at its decision and holds anything
   * read, and every route around its end is the last pick at its own
   * decision where one is known. A continuing route's end inside a nested
   * decision joins for it too, so the nested last pick decides which of
   * the two ways in is the reader's. A join out of a shared span's end,
   * or into item `target` where a span starts, is the reader's only by
   * that span's lead (`leadInto`, Phase 61 item 13c): an outer route and a
   * route nested in it can both be last picks.
   */
  function lastPickJoin(join: Join, target: number): boolean {
    if (!pickedWay(join)) return false;
    if (join.span !== undefined) {
      const lead = leadInto(join.span);
      if (lead?.decision !== join.decision || lead.route !== join.route)
        return false;
    }
    const into = spanStarting(target);
    return into === null || entersBy(join, into);
  }

  /**
   * Whether the step from `join` into the first item of span `ref` is the
   * way its lead (`leadInto`) came in. The step leaves the end of a route
   * whose `then` names `ref`, or of a span whose own `then` does, entered
   * from its lead: the innermost such of the join's own route and span and
   * of the routes and spans around the join's end decides. True where none
   * is found.
   */
  function entersBy(join: Join, ref: SpanRef): boolean {
    const ways: [Frame, SpanRef | undefined][] = [
      [join, decisions[join.decision].routes[join.route].then],
    ];
    if (join.span !== undefined) ways.push([join, spanOf(join.span).then]);
    let at = anchorOf(join.from);
    for (let depth = 0; depth <= 2 * decisions.length; depth += 1) {
      const holder = holderAt[at] ?? null;
      if (holder === null) break;
      if ("frame" in holder) {
        const { frame } = holder;
        ways.push([frame, decisions[frame.decision].routes[frame.route].then]);
        at = decisions[frame.decision].afterIndex;
      } else {
        const led = leadInto(holder.ref);
        if (led !== null) ways.push([led, spanOf(holder.ref).then]);
        at = decisions[holder.ref.decision].afterIndex;
      }
    }
    const way = ways.find(
      ([, then]) => then !== undefined && sameSpan(then, ref),
    );
    if (way === undefined) return true;
    const lead = leadInto(ref);
    return (
      lead === null ||
      (lead.decision === way[0].decision && lead.route === way[0].route)
    );
  }

  /** Whether two span references name the same span. */
  function sameSpan(a: SpanRef, b: SpanRef): boolean {
    return a.decision === b.decision && a.span === b.span;
  }

  /** The span whose first item is item `index`, or null. Static. */
  function spanStarting(index: number): SpanRef | null {
    if (spanStarts === null) {
      const map = new Map<number, SpanRef>();
      for (const decision of decisions)
        decision.shared.forEach((span, at) => {
          if (!map.has(span.startIndex))
            map.set(span.startIndex, { decision: decision.index, span: at });
        });
      spanStarts = map;
    }
    return spanStarts.get(index) ?? null;
  }

  /**
   * `lastPickJoin` short of its span lead check: the join's route is the
   * last pick at its decision and holds anything read, and every route
   * around its end is the last pick at its own decision where one is known.
   */
  function pickedWay(join: Join): boolean {
    if (lastPick.get(join.decision) !== join.route) return false;
    if (!routeSeen(decisions[join.decision].routes[join.route])) return false;
    return framesAround(anchorOf(join.from)).every(
      (frame) => (lastPick.get(frame.decision) ?? frame.route) === frame.route,
    );
  }

  /**
   * The route the story says leads into shared span `ref`
   * (docs/content-format.md, "Branches"), where no reading or landing has
   * said (`leadInto`): the first lead whose end is the way the reader last
   * came by the last picks (`pickedWay`), else a played one, else the
   * first; null for a span no route leads into. Of two such ways, one
   * nested in the other's route is the reader's: the picks left that route
   * before its end.
   */
  function spanLead(ref: SpanRef): Frame | null {
    const all = leads[ref.decision][ref.span];
    const picked = all.filter((lead) =>
      pickedWay({
        from: itemScreen(decisions[lead.decision].routes[lead.route].endIndex),
        ...lead,
      }),
    );
    return (
      picked.find(
        (lead) =>
          !picked.some(
            (other) =>
              other.decision !== lead.decision &&
              insideRoute(other, lead.decision, lead.route),
          ),
      ) ??
      all.find((lead) => isPlayed(lead.decision, lead.route)) ??
      all[0] ??
      null
    );
  }

  /**
   * The screen before `screen` in story order, or null at the start. With
   * `seenOnly` every candidate step must come from read content (a join's
   * route end, the item before, a returning route's end before a choice
   * screen), except the join of the reader's last pick, which needs only
   * its route to hold anything read (`lastPickJoin`); without it the same
   * order picks among all of them, seen or not (`seenBehind` walks those
   * over unseen content).
   */
  function backwardOf(screen: Screen, seenOnly: boolean): Screen | null {
    if (screen.kind === "choice") return choiceBefore(screen);
    const read = (index: number) => !seenOnly || visited.has(index);
    const index = screen.index;
    const frame = innermost[index];
    if (
      frame !== null &&
      decisions[frame.decision].routes[frame.route].startIndex === index &&
      !strays.has(strayKey({ frame }))
    ) {
      // The choice screen that leads into this route: after a returning
      // last pick (whose end was read, under `seenOnly`) when this is the
      // continuing route.
      const decision = decisions[frame.decision];
      const via =
        frame.route === decision.continuingRoute
          ? returnVia(decision, read)
          : -1;
      return {
        kind: "choice",
        decision: decision.index,
        next: frame.route,
        via,
      };
    }
    // A following decision passed on to here (no route takes the pick at
    // the decision it follows) comes back to its `after` item, as the
    // step forward from there leads here.
    for (const passed of passesInto(index)) {
      if (passesFollowing(passed) && read(passed.afterIndex))
        return itemScreen(passed.afterIndex);
    }
    // A join comes back by the route last picked at its decision (a pure
    // choice's fall-through too) whenever that route holds anything read,
    // its end read or not, so the walk passes over an unseen end to the
    // route's last read item (docs/plan.md Phase 39). Else by the
    // continuing route, else by the plain step from the item before, else
    // by the first joining route.
    // Only a join whose step forward lands here now (a route or span the
    // reader strayed into reads on past its end, `holderIn`).
    const all = joinsTo(index).filter((join) => {
      const step = forwardOf(join.from);
      return step?.kind === "item" && step.index === index && onWalk(join);
    });
    // Of several such joins (a route's own end, and a span its nested route
    // led into), the one the reader came by whose end was read: where two
    // ways both follow the last picks, the one reading last came by.
    const picked = all.filter((join) => lastPickJoin(join, index));
    const came = cameFrom.get(index);
    const lastPicked =
      picked.find((join) => anchorOf(join.from) === came) ??
      picked.find((join) => read(anchorOf(join.from))) ??
      picked[0];
    if (lastPicked !== undefined) return lastPicked.from;
    const joins = all.filter((join) => read(anchorOf(join.from)));
    const preferred =
      joins.find((join) => pickFor(decisions[join.decision]) === join.route) ??
      joins.find(
        (join) => decisions[join.decision].continuingRoute === join.route,
      );
    if (preferred !== undefined) return preferred.from;
    if (index > 0) {
      const step = forwardOf(itemScreen(index - 1));
      if (step?.kind === "item" && step.index === index && read(index - 1))
        return itemScreen(index - 1);
    }
    return joins[0]?.from ?? null;
  }

  /**
   * Whether a join is on the walk now (docs/plan.md Phase 63 item 8c), so
   * a walk back from past a pure choice's region comes by the way reading
   * came. A join out of a between-only span's end is when the step from
   * its lead's end goes into the span (`walkSkipsBetween`), not past it,
   * so the walk back never passes a scene reading skipped; the static
   * table holds both steps (`positionally`). A join from a pure choice's
   * screen past its region (no `over`) is when the step off the end its
   * `via` names reaches that screen, through the screens of nested closes
   * (`stepBefore`): a route ending on the last item of a nested span or
   * route steps as that holder's end does, which may stop there or go on
   * by another way. Any other join is.
   */
  function onWalk(join: Join): boolean {
    const { from } = join;
    if (from.kind === "choice" && from.next < 0 && from.over === undefined) {
      if (from.via < 0 || stepBefore(from) === null) return false;
    }
    if (join.span === undefined || join.span.decision !== join.decision)
      return true;
    const decision = decisions[join.decision];
    const route = decision.routes[join.route];
    if (route.then === undefined || !sameSpan(route.then, join.span))
      return true;
    return (
      !betweenOf(decision, route) || !walkSkipsBetween(decision, join.route)
    );
  }

  /**
   * The `via` of the choice screen the walk passes on the way back from a
   * decision's continuing route: a returning last pick there whose end was
   * read (`read`), else a `"return"` shared span of the decision whose way
   * in is the reader's (`leadInto`) and whose end was read; -1 for the
   * choice screen over the `after` item.
   */
  function returnVia(
    decision: ResolvedDecision,
    read: (index: number) => boolean,
  ): number {
    const picked = lastPick.get(decision.index) ?? -1;
    if (picked < 0 || picked === decision.continuingRoute) return -1;
    const route = decision.routes[picked];
    if (route.then === undefined)
      return returns(route) && read(route.endIndex) ? picked : -1;
    const at = decision.shared.findIndex((span, index) => {
      if (span.result !== "return" || !read(span.endIndex)) return false;
      const lead = leadInto({ decision: decision.index, span: index });
      return (
        lead !== null &&
        pickedWay({
          from: itemScreen(
            decisions[lead.decision].routes[lead.route].endIndex,
          ),
          ...lead,
        })
      );
    });
    return at < 0 ? -1 : decision.routes.length + at;
  }

  /**
   * The screen a step forward from which reaches choice screen `screen`:
   * the item it stands over, or a choice screen over that item that the
   * item's step passes first, a nested pure choice closing past the end of
   * the route holding it on the way to the enclosing decision's screen
   * (docs/plan.md Phase 63 item 8c). Null when the item's step does not
   * reach `screen`.
   */
  function stepBefore(screen: ChoiceScreen): Screen | null {
    const key = screenKey(screen);
    let before: Screen = itemScreen(anchorOf(screen));
    let step = forwardOf(before);
    for (let n = 0; step?.kind === "choice" && n <= decisions.length; n += 1) {
      if (screenKey(step) === key) return before;
      before = step;
      step = forwardOf(step);
    }
    return null;
  }

  /**
   * Where a step back from choice screen `screen` goes: the screen before
   * it on the item's way (`stepBefore`), so a step back from each screen
   * of a chain of closes comes to the one before it, as the step forward
   * goes; else the item it stands over.
   */
  function choiceBefore(screen: ChoiceScreen): Screen {
    return stepBefore(screen) ?? itemScreen(anchorOf(screen));
  }

  /**
   * The first item screen a walk forward from choice screen `screen`
   * reaches: past the choice screens a chain of nested closes passes
   * (`stepBefore`); null at a stop.
   */
  function onwardItem(screen: ChoiceScreen): ItemScreen | null {
    let step = forwardOf(screen);
    for (let n = 0; step?.kind === "choice" && n <= decisions.length; n += 1)
      step = forwardOf(step);
    return step?.kind === "item" ? step : null;
  }

  /**
   * Whether the wheel may show a screen: only seen content. A choice screen
   * counts as seen when the step on from it was read (past any choice
   * screens a chain of nested closes passes, `onwardItem`) and the item
   * under it (whose picture it shows) was too.
   */
  function screenSeen(screen: Screen): boolean {
    if (screen.kind === "item") return visited.has(screen.index);
    const onward = onwardItem(screen);
    return (
      onward !== null &&
      visited.has(onward.index) &&
      visited.has(anchorOf(screen))
    );
  }

  /** A screen as a key, so a walk can tell one it has passed. */
  function screenKey(screen: Screen): string {
    return screen.kind === "item"
      ? `i${String(screen.index)}`
      : `c${String(screen.decision)}:${String(screen.next)}:${String(screen.via)}:${String(screen.over ?? -1)}`;
  }

  /**
   * One step of the wheel's path back (docs/plan.md Phases 27, 39): the
   * step `backwardOf` takes from read content, when the screen it reaches
   * is seen (a last-picked route's join may reach an unseen end);
   * otherwise the story-order step back taken whether seen or not. Null at
   * the start. The target sound walks this same path (`itemBefore`).
   */
  function stepBack(screen: Screen): Screen | null {
    const seen = backwardOf(screen, true);
    if (seen !== null && screenSeen(seen)) return seen;
    return backwardOf(screen, false);
  }

  /**
   * Where a back notch lands: `stepBack` repeated through unseen screens
   * (content added since the reader passed, or skipped by a jump) to the
   * nearest seen one. Null when no seen screen lies behind. A screen met
   * twice ends the search: a malformed table can make the steps loop, and
   * there are finitely many screens.
   */
  function seenBehind(here: Screen): Screen | null {
    const passed = new Set<string>();
    let screen: Screen | null = here;
    while (screen !== null && !passed.has(screenKey(screen))) {
      passed.add(screenKey(screen));
      screen = stepBack(screen);
      // A timed item is no place to stop: the walk passes over it.
      if (screen !== null && screenSeen(screen) && !timedScreen(screen))
        return screen;
    }
    return null;
  }

  /**
   * Where a forward notch lands: the next screen in story order, past the
   * timed items (`moveOn`) the reader has seen, or null when that is
   * unseen or there is none.
   */
  function seenAhead(here: Screen): Screen | null {
    const passed = new Set<string>([screenKey(here)]);
    let screen = forwardOf(here);
    while (screen !== null && screenSeen(screen) && timedScreen(screen)) {
      if (passed.has(screenKey(screen))) return null;
      passed.add(screenKey(screen));
      screen = forwardOf(screen);
    }
    return screen !== null && screenSeen(screen) ? screen : null;
  }

  /** Whether `screen` is a timed item's (`moveOn`). */
  function timedScreen(screen: Screen): boolean {
    return screen.kind === "item" && timedAt[screen.index] === true;
  }

  /**
   * The stop a landing at item `index` goes to (docs/content-format.md,
   * "Timing"): `index` itself, unless it moves on by itself (`moveOn`);
   * then "the stop before", the nearest item before it on the wheel's
   * path back (`stepBack`) that does not, short of a choice screen; with
   * none (a story or route opening on timed items), the first item after
   * them in story order that does not, the timed items on the way
   * `passed`. With neither, `index`. `crossed` says the stop lies in
   * another route or span than `index` (the way back went through a
   * join), so a landing there opens the stop's own frames.
   */
  function stopFor(index: number): {
    index: number;
    crossed: boolean;
    passed: readonly number[];
  } {
    const here = { index, crossed: false, passed: [] };
    if (timedAt[index] !== true) return here;
    const passed = new Set<string>();
    let screen: Screen | null = itemScreen(index);
    while (screen !== null && screen.kind === "item") {
      if (passed.has(screenKey(screen))) break;
      passed.add(screenKey(screen));
      screen = stepBack(screen);
      if (screen?.kind === "item" && timedAt[screen.index] !== true) {
        const stop = screen.index;
        return {
          index: stop,
          crossed: holderKey(stop) !== holderKey(index),
          passed: [],
        };
      }
    }
    const over: number[] = [index];
    let ahead: Screen | null = forwardOf(itemScreen(index));
    while (ahead?.kind === "item" && timedAt[ahead.index] === true) {
      if (over.includes(ahead.index)) return here;
      over.push(ahead.index);
      ahead = forwardOf(ahead);
    }
    if (ahead?.kind !== "item" || holderKey(ahead.index) !== holderKey(index))
      return here;
    return { index: ahead.index, crossed: false, passed: over };
  }

  /** The route or span holding item `index`, as a key ("" on the main line). */
  function holderKey(index: number): string {
    const holder = holderAt[index] ?? null;
    return holder === null ? "" : strayKey(holder);
  }

  /**
   * A landing's stop (`stopFor`), the timed items it passes on the way
   * marked seen as a skip passes them, so `u` and the end card do not
   * send the reader back to them.
   */
  function landingAt(index: number): number {
    const stop = stopFor(index);
    for (const timed of stop.passed) markShown(timed);
    return stop.index;
  }

  /** The screen on show now, as the walk sees it. */
  function currentScreen(): Screen {
    if (pendingChoice === null) return itemScreen(cursor);
    const decision = decisions[pendingChoice.decision];
    const via = pendingChoice.via;
    const next =
      pendingChoice.walk ??
      (via < 0 ? pickFor(decision) : decision.continuingRoute);
    const { over } = pendingChoice;
    return {
      kind: "choice",
      decision: decision.index,
      next,
      via,
      ...(over === undefined ? {} : { over }),
    };
  }

  /**
   * The played-this-pass record as of item `anchor` in story order
   * (docs/plan.md Phase 27): the walk's starting record without every
   * decision at or after the anchor (a route going back with content by
   * the decision it goes back to, `passAnchor`), plus the routes
   * enclosing it.
   */
  function passAt(anchor: number, landed = false): readonly RouteSet[] {
    const map = passBefore(passBase ?? passNow(), anchor, null, landed);
    for (const frame of framesAround(anchor)) {
      const routes = map.get(frame.decision) ?? new Set<number>();
      routes.add(frame.route);
      map.set(frame.decision, routes);
    }
    return routeSets(map);
  }

  /** A walk begins, unless one is on: the record it goes by is kept. */
  function leaveReading(): void {
    if (passBase !== null) return;
    passBase = passNow();
    leftPlayed = passBase;
    leftHalfway = halfway();
    leftOpen = openFrames();
    leftAt = anchorOf(currentScreen());
    walkedFrom = whole()
      ? {
          index: leftAt,
          jumps: jumpsBehind,
          offered:
            pendingChoice?.via === BACK_VIA ? pendingChoice.decision : -1,
        }
      : null;
  }

  /**
   * The routes reading is in the middle of, where something they lead to is
   * not read yet: the open ones, and those they were come to through while
   * a decision on the way has more to read, whose offer or close at a
   * span's end (`spanReturn`) would open them again. By whole routes any of
   * them may be the only way on to something not read.
   */
  function halfway(): Way[] {
    const found: Way[] = [];
    let more = false;
    for (const way of wayTo(cursor)) {
      const { frame } = way;
      if (more || stack.some((open) => sameFrame(open, frame))) found.push(way);
      const decision = decisions[frame.decision];
      more ||=
        nextAutoRoute(decision) >= 0 ||
        (decision.continuingRoute < 0 && closesInside(decision));
    }
    // A followed choice with a route left goes back there from past it.
    for (const { decision } of followedChoices(false))
      for (const way of nextAutoRoute(decisions[decision]) >= 0
        ? wayTo(decisions[decision].afterIndex)
        : [])
        if (!found.some((one) => sameFrame(one.frame, way.frame)))
          found.push({ ...way, led: true });
    const leadsOn = ({ frame: { decision, route } }: Way): boolean => {
      const own = decisions[decision].routes[route];
      const scenes = own.then === undefined ? [] : chainOf(own.then);
      return [own, ...scenes.map(spanOf)].some(unreadIn);
    };
    if (!whole() && !found.some(leadsOn)) return [];
    return found.filter((way) => {
      const { decision, route } = way.frame;
      if (decisions[decision].routes[route].filler === true) return false;
      const done = completed.get(decision)?.has(route) === true;
      return whole() || !done || leadsOn(way);
    });
  }

  /**
   * The routes a reading comes through to item `index`, inner first: each
   * route holding it or a decision on the way, and where a shared span does,
   * the route that `led` into it.
   */
  function wayTo(index: number): Way[] {
    const way: Way[] = [];
    let at = index;
    for (let depth = 0; depth <= 2 * decisions.length; depth += 1) {
      const holder = holderAt[at] ?? null;
      if (holder === null) break;
      const led = "ref" in holder;
      const frame = led ? leadInto(holder.ref) : holder.frame;
      if (frame !== null) way.push({ frame, led });
      const on = frame ?? (led ? holder.ref : holder.frame);
      at = decisions[on.decision].afterIndex;
    }
    return way;
  }

  /** Whether a route or shared span holds an item not read yet. */
  function unreadIn(span: { startIndex: number; endIndex: number }): boolean {
    for (let i = span.startIndex; i <= span.endIndex; i += 1)
      if (!visited.has(i) && !fillerItem[i]) return true;
    return false;
  }

  function sameFrame(a: ContextFrame, b: ContextFrame): boolean {
    return a.decision === b.decision && a.route === b.route;
  }

  /**
   * A jump lands at item `index`, the record of this pass as it stands
   * there: of the routes reading was in the middle of (`leftHalfway`), one
   * the landing is not in counts as unplayed, so Play all routes offers it
   * again and its rest is not lost. In one that holds the landing, a route
   * of a decision nested in it may go on elsewhere at its end: that
   * decision's continuing route counts as unplayed, to read on to the rest.
   * The record the walk goes by (`passBase`) loses them too.
   */
  function offerHalfway(index: number): void {
    const offer = (decision: number, route: number): void => {
      unplayThisPass(decision, route);
      passBase =
        passBase?.map((set) =>
          set.decision === decision
            ? { decision, routes: set.routes.filter((at) => at !== route) }
            : set,
        ) ?? null;
      if (!whole()) return;
      rereads(decision, route);
      // Nothing on the way from here comes back to one behind the landing.
      if (regionEnds[decision] < index) offerAgain(decision);
    };
    const way = wayTo(index);
    // A route not played yet, or offered again by a jump before this one, is
    // not read by a landing in the scene it goes into.
    for (const { frame, led } of way) {
      const { decision, route } = frame;
      const played = leftPlayed.find((set) => set.decision === decision);
      if (!led || played?.routes.includes(route)) continue;
      if (whole() || unreadIn(decisions[decision].routes[route]))
        offer(decision, route);
    }
    if (index === leftAt) leftHalfway = [];
    for (const { frame, led } of leftHalfway) {
      const at = way.findIndex((one) => sameFrame(one.frame, frame));
      // Come to again in a scene its route goes into, the rest is before it.
      if (at < 0 || (way[at].led && !led)) offer(frame.decision, frame.route);
      if (at < 1) continue;
      const inner = way[at - 1].frame.decision;
      const leaves = way.slice(0, at).some(({ frame: { decision, route } }) => {
        const { then, returnTo } = decisions[decision].routes[route];
        const to = returnTo ?? then?.decision ?? inner;
        return to !== inner && encloses(to, inner);
      });
      const { continuingRoute } = decisions[inner];
      if (leaves && continuingRoute >= 0) offer(inner, continuingRoute);
    }
    leftHalfway = [];
  }

  /**
   * The wheel and `e`: show a screen of the walk (header, "Timeline"). Skip
   * mode ends, a burst or one armed on the choice left; an item arrives
   * unsettled with its own hold, a choice screen settled, its walk route
   * highlighted, waiting for a pick. Nothing is marked seen or played; the
   * played-this-pass record rewinds to it.
   */
  function showScreen(screen: Screen, arrives: "walk" | "jump"): void {
    skipping = false;
    skipArmed = false;
    cancelAutoPick();
    // The span walked into keeps the route that led in; a route walked into
    // leads into its spans from now on (`noteLeads`).
    noteLeads();
    leaveReading();
    if (arrives === "jump" && whole()) endDetours();
    const anchor = anchorOf(screen);
    const kept = arrives === "jump" && whole() ? landedRecord(anchor) : null;
    if (
      arrives === "walk" &&
      screen.kind === "item" &&
      walkedFrom?.index === screen.index &&
      walkedFrom.jumps === jumpsBehind &&
      passBase !== null
    ) {
      restorePass(passBase);
      passBase = null;
      // The choice left was come back to from here, not by the story's step.
      if (walkedFrom.offered >= 0) offerAgain(walkedFrom.offered);
    } else restorePass(passAt(anchor, arrives === "jump"));
    if (screen.kind === "choice" && goesBackTo(screen))
      leftByGoingBack(screen.decision, anchor);
    stack.length = 0;
    // A loop, not a spread: the frames are bounded only by the decisions.
    for (const frame of framesAround(
      screen.kind === "item"
        ? screen.index
        : decisions[screen.decision].afterIndex,
      kept !== null,
    )) {
      stack.push(frame);
      if (kept !== null) setLastPick(frame.decision, frame.route);
    }
    if (kept !== null) noteStrays(anchor);
    if (kept !== null) landIn(kept);
    if (arrives === "jump") offerHalfway(anchor);
    if (kept !== null) passBase = null;
    noteLeads();
    noteBetweenAt(anchor, arrives === "walk");
    cursor = drawnOf(screen);
    jumpShown = null;
    transition = "nav";
    arrive(arrives);
    chainHeadAt = chainHeadMarkFor(cursor, false);
    if (screen.kind === "item") {
      pendingChoice = null;
      beginItem();
    } else {
      pendingChoice = {
        decision: screen.decision,
        continueOption: offersContinue(decisions[screen.decision]),
        via: screen.via,
        walk: screen.next,
        ...(screen.over === undefined ? {} : { over: screen.over }),
      };
      settled = true;
      holdElapsed = false;
      endedCount = 0;
      segment = null;
      cancelTimer();
    }
    emit();
  }

  /**
   * On decision `outer`'s choice screen offered again by a route going
   * back that ends on item `end` (`BACK_VIA`), the record as reading left
   * it there (`returnToChoice`): under Play all routes a route going back
   * with content leaves the routes it came in by unplayed this pass.
   */
  function leftByGoingBack(outer: number, end: number): void {
    if (!settings.playAllRoutes) return;
    const around = framesAround(end);
    const back = around.find((frame) => {
      const route = decisions[frame.decision].routes[frame.route];
      return route.returnTo === outer && route.endIndex === end;
    });
    if (back === undefined) return;
    if (decisions[back.decision].routes[back.route].filler === true) return;
    for (const left of wayIn(back.decision, outer))
      unplayThisPass(left.decision, left.route);
  }

  /**
   * Whether the media half of the current item's gate is met. Only a
   * standalone video gates on media: a `holdSeconds` video is background and
   * time-driven only, a video under a `text` chain loops beneath the chain
   * ungated, and every other type has no media condition. A video without
   * `holdSeconds` completes when BOTH its time bound has elapsed (checked at
   * the timer) AND `endedCount` has reached `loopCount` (checked at each
   * `mediaEnded()`), whichever happens last. A settled item bypasses the gate
   * entirely — its wait ended on the reader's press or on a resume landing,
   * so ended counts are irrelevant to it (and `mediaEnded()` ignores it):
   * under auto-forward it moves on at its time bound (Phase 43).
   *
   * The ended half applies only while the renderer can actually report it.
   * Below the seen edge (`cursor < frontier - 1`) a NAV arrival shows a still
   * — the poster rule for scrubbing back over read content (
   * docs/content-format.md, "Timing"; `playbackModeFor` in render/visual.ts)
   * — and a still never plays, so no pass report can ever arrive: waiting for
   * one froze auto-advance on a navigated re-entry of a range video
   * (docs/plan.md Phase 16, "Auto-forward stall at part-012"). There the gate
   * is the time bound alone, and that bound IS the full replay of the plan —
   * `videoGateMs` sums the first pass and every loop pass exactly as forward
   * play does — so an item entered by navigation (wheel, `goTo()`, `e`, a
   * restore) becomes eligible when its plan's replay time has elapsed, the
   * same shape an image completes on. A forward ADVANCE below the edge does
   * play the clip and does report its passes; leaving the bound as the whole
   * gate there is what makes auto pacing match playback whether or not the
   * element managed to play. At the seen edge the visual plays on a fresh
   * entry and reports its passes, and the ended count gates there as always.
   * An active segment (docs/plan.md Phase 49) meets the gate too: the
   * segment's loop reports no passes, and the reader chose the view.
   */
  function mediaGateSatisfied(): boolean {
    if (settled || segment !== null) return true;
    const item = items[cursor];
    if (item.type !== "video") return true;
    if (item.holdSeconds !== undefined || !countsPasses(cursor)) return true;
    // Below the edge the bound paces the item alone: a nav arrival never
    // plays, and an advance's replay lasts exactly this long anyway.
    if (cursor < Math.min(highestSeen + 1, count) - 1) return true;
    return endedCount >= videoLoops(item);
  }

  /**
   * Whether the video item `index`'s pass ends gate it: not under a text
   * chain, unless it moves on when its passes end (`moveOn: "media"`,
   * which a chain does not change); never when it is timed in seconds.
   */
  function countsPasses(index: number): boolean {
    const moveOn = timedAt[index] ? items[index].moveOn : undefined;
    if (moveOn !== undefined) return moveOn === "media";
    return !nextIsText(index);
  }

  function onHoldElapsed(): void {
    // A part of a line before its last: the next part shows.
    if (linePart !== null && linePart.index < linePart.parts.length - 1) {
      showPart(linePart.index + 1);
      return;
    }
    holdElapsed = true;
    // The time half of the gate has elapsed; a video auto-advances only when
    // its ended count has reached `loopCount` too (docs/content-format.md,
    // "Timing").
    if (!mediaGateSatisfied()) return;
    moveForward();
  }

  /**
   * Leave the item under the cursor for the next one, unless a decision
   * fires here or the current route span ends here. Both are forward
   * settle-points, so they come before the plain step (docs/plan.md
   * Phase 13).
   */
  function moveForward(): void {
    if (count === 0 || destroyed) return;
    if (whole()) {
      if (following.over !== cursor || passBase !== null) goForward("read");
      else {
        // Over is over: what the walk to the end closed is not walked again.
        settled = true;
        emit();
      }
      return;
    }
    if (fireDecision("read")) return;
    if (atRouteEnd()) {
      handleRouteEnd("read");
      return;
    }
    if (nothingFollows()) {
      // The story ends here: the shown item is simply settled.
      settled = true;
      emit();
      return;
    }
    showItem(cursor + 1, "advance", "read");
  }

  /**
   * The segments a step walks, with the stage's time (docs/plan.md Phase
   * 49, "Video segments"), or null when no step can be made here: the
   * cursor must be the last item of its chain — the video item itself when
   * no `text` follows it, else the chain's last `text` item, so the lines
   * come first — its visual a video with `segments`, and the stage playing
   * that video (the clock reports a time; a still or no video reports
   * null). Space's step (`advance`) reads it; Left and Right (Phase 49
   * item 5) step under the same conditions, each with its own target.
   */
  function segmentStage(): {
    segments: readonly VideoSegment[];
    time: number;
  } | null {
    if (videoClock === null || nextIsText(cursor)) return null;
    const visual = items[visualAt(cursor)];
    if (visual.type !== "video") return null;
    const { segments } = visual;
    if (segments === undefined || segments.length === 0) return null;
    const time = videoClock();
    return time === null ? null : { segments, time };
  }

  /**
   * The segment a forward step goes to, or -1 when none is left: after a
   * step, the next one by index — never by re-reading the time, since a
   * seek can land a hair before its target — and before any, the first
   * one starting strictly after the stage's time.
   */
  function nextSegment(stage: {
    segments: readonly VideoSegment[];
    time: number;
  }): number {
    if (segment !== null)
      return segment + 1 < stage.segments.length ? segment + 1 : -1;
    return stage.segments.findIndex((view) => view.startSeconds > stage.time);
  }

  /**
   * The segment a backward step goes to, or -1 when there is none: after a
   * step, the one before the active segment by index; before any, the one
   * before the segment the stage's time is in, or, with the time in no
   * segment, the last one starting before the time.
   */
  function previousSegment(stage: {
    segments: readonly VideoSegment[];
    time: number;
  }): number {
    if (segment !== null) return segment - 1;
    const { segments, time } = stage;
    const within = segments.findIndex(
      (view) => view.startSeconds <= time && time < view.endSeconds,
    );
    if (within >= 0) return within - 1;
    let last = -1;
    segments.forEach((view, index) => {
      if (view.startSeconds < time) last = index;
    });
    return last;
  }

  /**
   * Left or Right (Phase 49 item 5): the step `target` picks, made as
   * Space makes it (the item settles, the segment shows), only where
   * Space's own step would be made — manual reading, no choice or
   * auto-pick open, `segmentStage()` non-null. Auto-forward and skip
   * leave the arrows inert: only a manual press steps segments, and an
   * arrow is no Space, so it does not turn either mode off. No target, no
   * change and no emit.
   */
  function arrowStep(
    target: (stage: {
      segments: readonly VideoSegment[];
      time: number;
    }) => number,
  ): void {
    if (destroyed || count === 0) return;
    if (autoPick !== null || pendingChoice !== null) return;
    if (skipping || autoAdvance || timedAt[cursor]) return;
    const stage = segmentStage();
    const index = stage === null ? -1 : target(stage);
    if (index < 0) return;
    if (!settled) {
      settled = true;
      cancelTimer();
    }
    showSegment(index);
  }

  /**
   * Makes segment `index` the active one (`MachineState.segment`): a state
   * change, not an arrival — the cursor, seen set, transition, arrival and
   * chain head stay. A pending hold re-times: the media gate is met now.
   */
  function showSegment(index: number): void {
    segment = index;
    retime();
    emit();
  }

  /**
   * Skip-mode dwell elapsed. One step forward: a media item consumes one
   * dwell, a plain `text` line none (`skipStopsAt`), but every line is still
   * stepped onto here, one at a time, so each is shown, marked seen and
   * recorded, and every stop rule below applies to it. A decision reached is
   * NOT auto-resolved any more: its overlay opens and the burst ends
   * (docs/plan.md Phase 16) — only `playAllRoutes` still flows through.
   * The mode ends when
   * the step moves onto content the reader has not seen with `skipAll` off,
   * or when nothing unseen is left to visit; the ending item is then shown
   * normally, its auto-advance armed per its own hold.
   */
  function skipTick(): void {
    if (destroyed || count === 0) return;
    timedShown = timedAt[cursor] && (timedShown || skipStopsAt(cursor));
    if (skipWouldReveal()) {
      exitSkip(); // stop ON the last seen item (docs/plan.md Phase 18)
      emit();
      return;
    }
    if (whole()) {
      goForward("skip");
      return;
    }
    if (fireDecision("skip")) return;
    if (atRouteEnd()) {
      handleRouteEnd("skip");
      return;
    }
    if (nothingFollows()) {
      // Dwell elapsed where the story ends; nothing is left to skip.
      skipping = false;
      beginItem();
      emit();
      return;
    }
    const next = cursor + 1;
    if (!visited.has(next) && !settings.skipAll) {
      // Never reveal (docs/plan.md Phase 18): stop ON the last seen item,
      // which plays from here under its own normal hold.
      exitSkip();
      emit();
      return;
    }
    // Stepping onto the last seen item before the frontier ends the burst
    // there: the item is shown under its normal hold, never a dwell. Onto
    // the last item of a route with `then`, or of its span, the step after
    // it is that end's own (`endStep`: none to reveal where it opens a
    // choice or closes the decision), not the item after it in the array.
    const frame = stack[stack.length - 1];
    const spanEnd =
      frame !== undefined &&
      next === frameEnd(frame) &&
      decisions[frame.decision].routes[frame.route].then !== undefined;
    const after = spanEnd ? endStep(frame) : next + 1;
    if (
      (!spanEnd && next >= count - 1) ||
      (!settings.skipAll && after >= 0 && !visited.has(after))
    ) {
      skipping = false;
    }
    // A dwell step is a fast traverse, not a read: it arrives as nav, and the
    // burst ends at the seen edge (or on the last item), so the item it hands
    // back to normal timing plays either way.
    showItem(next, "nav", "skip"); // arms a dwell if skipping, else the item's normal hold
  }

  /**
   * Whether skip's next forward step would SHOW an unseen item with
   * `skipAll` off (docs/plan.md Phase 18): a route end joining at an unseen
   * `continueAt` (`endJoins`), or a plain step onto an unseen item. A
   * decision here opens its overlay instead (no reveal), and a re-offer
   * reveals nothing either; a following decision that shows no choice
   * reveals what it steps to (`followTarget`) when that is unseen.
   */
  function skipWouldReveal(): boolean {
    if (settings.skipAll) return false;
    if (whole()) {
      const next = peek();
      return next.kind === "item" && !visited.has(next.index);
    }
    const fires = relevantDecision(cursor);
    if (fires >= 0) {
      // A following decision opens no choice: its step shows its target.
      const target = followTarget(decisions[fires]);
      return target >= 0 && !visited.has(target);
    }
    if (atRouteEnd()) {
      const target = endStep(stack[stack.length - 1]);
      return target >= 0 && !visited.has(target);
    }
    return !nothingFollows() && !visited.has(cursor + 1);
  }

  /**
   * Whether Tab here starts a burst: something follows the item under the
   * cursor (`nothingFollows`, docs/plan.md Phase 43: where the story ends a
   * burst would only end itself after one dwell) and the step would not
   * reveal unseen content (`skipWouldReveal`). Otherwise the press does
   * nothing, and an armed answer landing here turns skip off.
   */
  function skipCanStart(): boolean {
    return !nothingFollows() && !skipWouldReveal();
  }

  /**
   * Whether the forward step off route `routeIdx`'s last item joins at the
   * decision's `continueAt` (`handleRouteEnd`): with play-all off, for the
   * continuing route and a `continue` route; under play-all, for the
   * continuing route when it is the one play-all plays last, and for
   * either once no route of the decision is left unplayed this pass (until
   * then play-all re-offers the choice there, as at a `return` route's
   * end, so every route still plays once, the last route last).
   */
  function endJoins(decision: ResolvedDecision, routeIdx: number): boolean {
    const route = decision.routes[routeIdx];
    if (!joinsAtContinue(route)) return false;
    return passJoins(decision, route.continuing ? routeIdx : -1);
  }

  /**
   * Whether an end that joins at `decision`'s `continueAt` in story order
   * joins now (`endJoins`, `spanJoins`): always with play-all off; under
   * play-all, from the continuing route (`continuing`, else -1), which it
   * plays last, from any route of a decision read by whole routes, and from
   * any once no route of the decision is left unplayed this pass.
   */
  function passJoins(decision: ResolvedDecision, continuing: number): boolean {
    if (!settings.playAllRoutes || isWhole(decision)) return true;
    // Play-all's last route joins, but not one come into past its start (a
    // jump into a scene it leads to, `offerHalfway`): that is still to play.
    if (continuing >= 0 && isPassPlayed(decision.index, continuing))
      return true;
    return nextAutoRoute(decision) < 0;
  }

  /**
   * Whether the step off the end of shared span `ref` of `decision`,
   * entered from the route of `frame`, joins at the decision's
   * `continueAt` (docs/content-format.md, "Branches"): a `"continue"` span,
   * as a `"continue"` route's end does (`passJoins`), the continuing
   * route's own span as that route's end does.
   */
  function spanJoins(
    decision: ResolvedDecision,
    ref: SpanRef,
    frame: Frame,
  ): boolean {
    if (spanOf(ref).result !== "continue") return false;
    const continuing =
      frame.decision === decision.index &&
      frame.route === decision.continuingRoute
        ? frame.route
        : -1;
    return passJoins(decision, continuing);
  }

  /**
   * Whether the story is read by whole routes (header, "Whole routes"):
   * Play all routes is on and some decision tests an earlier pick.
   */
  function whole(): boolean {
    return hasTests && settings.playAllRoutes;
  }

  /** `choiceReach` by where the walk asks it. */
  function reachOf(): FollowTables {
    reachTables ??= followTables(
      choiceReach(decisions),
      regionEnds,
      (decision, route) => decisions[decision].routes[route].filler !== true,
    );
    return reachTables;
  }

  /**
   * Whether `decision` is read by whole routes: a choice some decision
   * tests, or a test whose answer is known. The ends of its routes read on
   * whatever routes are left. Any other decision plays as in a story
   * without tests.
   */
  function isWhole(decision: ResolvedDecision): boolean {
    if (!whole()) return false;
    return decision.follows >= 0
      ? isAnswered(decision)
      : reachOf().reachEnd(decision.index) >= 0;
  }

  /** Whether `decision` is a test whose answer is known. */
  function isAnswered(decision: ResolvedDecision): boolean {
    return (
      whole() && decision.follows >= 0 && followedRoute(decision) !== undefined
    );
  }

  /**
   * The route a decision firing takes without asking, -1 where it is passed
   * on, undefined where it asks: a test by the pick it follows, or the
   * route a detour goes to; and by whole routes a decision met again behind
   * the route being read, by the pick in force there.
   */
  function pickInForce(decision: ResolvedDecision): number | undefined {
    const aside = topDetour();
    if (aside?.decision === decision.index && aside.entered !== true)
      return aside.route;
    const taken = followedRoute(decision);
    if (taken !== undefined || !whole()) return taken;
    if (!readBefore(decision.afterIndex)) return undefined;
    const pick = lastPick.get(decision.index);
    // One a route went back from asks for its next, as it does today.
    const route = pick === undefined ? undefined : decision.routes[pick];
    return route?.returnTo !== undefined &&
      reads.turnOf(route.endIndex) >= 0 &&
      nextAutoRoute(decision) >= 0
      ? undefined
      : pick;
  }

  function topDetour(): FollowDetour | null {
    const { detours } = following;
    return detours[detours.length - 1] ?? null;
  }

  /**
   * The choices being followed whose reach is not behind. With `scoped`,
   * only those met since the detour being read began: the others wait for
   * its end.
   */
  function followedChoices(scoped: boolean): readonly FollowedChoice[] {
    const from = scoped ? (topDetour()?.since ?? -1) : -1;
    return following.choices.filter(
      (choice) => choice.done !== true && choice.first > from,
    );
  }

  /** The record of choice `decision` while it is followed, or null. */
  function followedNow(decision: number): FollowedChoice | null {
    return (
      following.choices.find(
        (choice) => choice.decision === decision && choice.done !== true,
      ) ?? null
    );
  }

  /**
   * Whether item `index` was read this pass in another route than the one
   * being read: one before it, or one of a detour or choice since.
   */
  function readBefore(index: number): boolean {
    const turn = reads.turnOf(index);
    return turn >= 0 && (turn !== following.reading || passesRead);
  }

  /** Whether the reader came to `decision` this pass. */
  function metThisPass(decision: number): boolean {
    return (
      passPlayed.has(decision) ||
      reads.turnOf(decisions[decision].afterIndex) >= 0
    );
  }

  /** Puts a record in force, its `reads` and `jumps` with it. */
  function keep(record: FollowRecord): void {
    following = record;
    reads = createReadRuns(record.reads);
    jumpsBehind = record.jumps.length;
  }

  /**
   * The record as reading on from item `index` has it (as `passAt` has the
   * played-this-pass record): the choices from there on are not made, what
   * was read from there on is unread but for what a route before the one
   * being read did, and the jumps past the wheel are not made. With `landed`
   * a jump came there: all that lies after it is unread, whatever read it.
   */
  function recordAt(
    index: number,
    landed = false,
    again: Frame | null = null,
  ): FollowRecord {
    const from = topDetour()?.since ?? -1;
    // The turn read at the item: that of the last route picked before it.
    let turn = Math.max(from, reads.turnOf(index), 0);
    for (const { decision, first, since } of following.choices)
      if (first > from && decisions[decision].afterIndex < index)
        turn = Math.max(turn, since);
    const made = following.choices.filter(
      ({ decision, first }) =>
        first <= from || first < turn || decisions[decision].afterIndex < index,
    );
    const dropped = made.length < following.choices.length;
    const choices = made.map((choice): FollowedChoice => {
      const { done: _done, ...open } = choice;
      return choice.since >= turn &&
        index <= reachOf().reachEnd(choice.decision)
        ? open
        : choice;
    });
    const { over, ...rest } = following;
    const reading = dropped ? turn : following.reading;
    // A test's route read out of its turn, before the test: still to enter.
    const detours = following.detours.map((detour): FollowDetour => {
      const { entered: _entered, ...before } = detour;
      return detour.exit === undefined &&
        index <= decisions[detour.decision].afterIndex
        ? before
        : detour;
    });
    const record: FollowRecord = {
      ...rest,
      reading,
      choices,
      detours,
      jumps: following.jumps.slice(0, jumpsBehind),
      ...(over === undefined || over !== index ? {} : { over }),
    };
    const kept = createReadRuns(reads.list());
    let after = index + 1;
    for (const { startIndex, endIndex } of readBeside(index, again)) {
      if (startIndex > after)
        kept.cut(after, startIndex - 1, landed ? 0 : reading);
      after = Math.max(after, endIndex + 1);
    }
    kept.cut(after, count, landed ? 0 : reading);
    // What was read past a jump the wheel went back over: in a detour begun
    // there, and in the turn a detour ended there came back to.
    for (const { since } of detoursAhead()) kept.cut(0, count, since);
    const ahead = following.jumps.slice(jumpsBehind);
    ahead.forEach(({ to, reading: turn }, n) => {
      const last = ahead[n + 1]?.from ?? walkedFrom?.index ?? to;
      kept.cut(Math.max(to, index + 1), last, turn);
    });
    return { ...record, reads: kept.list() };
  }

  /**
   * The routes past item `index` read before the one holding it, in story
   * order: the others played this pass of each decision around it, whose
   * last pick is the route the reading is in, and those that went back to a
   * choice before it (`passAnchor`). `again` is one more such route, about
   * to be read again from its start.
   */
  function readBeside(index: number, again: Frame | null): ResolvedRoute[] {
    const sets = passBase ?? passNow();
    const ahead = detoursAhead();
    const found: ResolvedRoute[] = [];
    for (const frame of [...framesAround(index), ...(again ? [again] : [])]) {
      if (lastPick.get(frame.decision) !== frame.route) continue;
      const known = sets.find(({ decision }) => decision === frame.decision);
      for (const route of known?.routes ?? []) {
        const other = decisions[frame.decision].routes[route];
        if (route === frame.route || other.startIndex <= index) continue;
        if (!readAhead(ahead, frame.decision, route)) found.push(other);
      }
    }
    for (const { decision, routes } of sets)
      for (const route of routes) {
        const { afterIndex, routes: all } = decisions[decision];
        if (afterIndex < index || passAnchor(decision, route) >= index)
          continue;
        if (!readAhead(ahead, decision, route)) found.push(all[route]);
      }
    return found.sort((a, b) => a.startIndex - b.startIndex);
  }

  /**
   * `recordAt` for a jump that lands at item `index`: a followed choice it
   * drops with a route left is offered again once reading is past it.
   */
  function landedRecord(index: number): FollowRecord {
    const record = recordAt(index, true);
    const exits = [...record.exits];
    for (const { decision } of followedChoices(false)) {
      if (record.choices.some((choice) => choice.decision === decision))
        continue;
      if (nextAutoRoute(decisions[decision]) < 0) continue;
      if (!exits.some(({ offer }) => offer === decision))
        exits.push(offerLater(decision));
    }
    return { ...record, exits };
  }

  /** Has a choice offered again once nothing else is left to read. */
  function offerAgain(decision: number): void {
    const { exits } = following;
    if (exits.some(({ offer }) => offer === decision)) return;
    following = { ...following, exits: [...exits, offerLater(decision)] };
  }

  /** A choice to be offered again (`FollowExit`), come to as it was. */
  function offerLater(decision: number): FollowExit {
    const { afterIndex } = decisions[decision];
    const frames = wayTo(afterIndex).map(({ frame }) => frame);
    return {
      ...(frames[0] ?? { decision, route: 0 }),
      index: afterIndex,
      offer: decision,
      stack: framesAround(afterIndex),
      picks: frames,
    };
  }

  /**
   * `recordAt` item `index`, which the wheel walked to, with the choices it
   * went by on its way forward there. A followed one still in reach that
   * reading has no record of is followed from there with its last pick. One
   * reading came to and that has a route left, never answered or not with
   * the reader's own way of leaving the others, its continuing route, is an
   * exit: it is offered in the end.
   */
  function walkedRecord(
    index: number,
    again: Frame | null = null,
  ): FollowRecord {
    const record = recordAt(index, false, again);
    let { turn } = record;
    const choices = [...record.choices];
    const exits = [...record.exits];
    decisions.forEach((decision, at) => {
      const { afterIndex } = decision;
      if (afterIndex >= index || isAnswered(decision)) return;
      if (choices.some((choice) => choice.decision === at)) return;
      const frames = wayTo(afterIndex).map(({ frame }) => frame);
      if (frames.some((frame) => lastPick.get(frame.decision) !== frame.route))
        return;
      const route = lastPick.get(at);
      if (route !== undefined && index <= reachOf().reachEnd(at)) {
        turn += 1;
        choices.push({ decision: at, route, first: turn, since: turn });
      } else if (
        route !== decision.continuingRoute &&
        nextAutoRoute(decision) >= 0 &&
        reads.turnOf(afterIndex) >= 0 &&
        regionEnd(decision) < index &&
        !exits.some(({ offer }) => offer === at)
      )
        exits.push(offerLater(at));
    });
    const reading = turn > record.turn ? turn : record.reading;
    return { ...record, turn, reading, choices, exits };
  }

  /** The record for a save (`MachinePlace`); empty where nothing is read whole. */
  function exportFollowing(): { following?: FollowRecord } {
    if (!whole()) {
      if (parked === null) return {};
      const { record, jumpsBehind: behind, here } = parked;
      const jumps = record.jumps.slice(0, behind);
      const { at } = record.parked;
      const picks =
        here?.arrival === arrival.number ? { picks: here.picks } : {};
      return { following: { ...record, jumps, parked: { at, ...picks } } };
    }
    return {
      following:
        passBase === null
          ? {
              ...following,
              reads: reads.list(),
              jumps: following.jumps.slice(0, jumpsBehind),
            }
          : walkedRecord(anchorOf(currentScreen())),
    };
  }

  /**
   * The route now open that goes back to an earlier choice, for a record
   * begun inside it: no countdown is known to have taken it, so it counts
   * as the reader's (`FollowRecord.asked`).
   */
  function askedHere(): { asked?: ContextFrame } {
    const frame = stack[stack.length - 1];
    return frame !== undefined &&
      decisions[frame.decision].routes[frame.route].returnTo !== undefined
      ? { asked: { decision: frame.decision, route: frame.route } }
      : {};
  }

  /**
   * Puts a saved record back, each piece only as this manifest has it. An
   * item new since inside a run of read ones is not read.
   */
  function restoreFollowing(saved: FollowRecord | undefined): void {
    keep(NOTHING_FOLLOWED);
    jumpShown = null;
    parked = null;
    if (!hasTests || (saved === undefined && !whole())) return;
    if (saved === undefined) {
      following = { ...following, ...askedHere() };
      return;
    }
    const item = (index: number) => asIndex(index, -1) >= 0 && index < count;
    const route = (frame: ContextFrame, none = false) =>
      asIndex(frame?.decision, -1) >= 0 &&
      decisions[frame.decision] !== undefined &&
      ((none && frame.route === -1) ||
        (asIndex(frame.route, -1) >= 0 &&
          decisions[frame.decision].routes[frame.route] !== undefined));
    const all = (frames: readonly ContextFrame[], none = false) =>
      frames.every((frame) => route(frame, none));
    const detour = (at: FollowDetour) =>
      route(at) && item(at.at) && all(at.stack) && all(at.picks, true);
    const { over, asked } = saved;
    const detours = saved.detours.filter(detour);
    keep({
      turn: saved.turn,
      reading: saved.reading,
      choices: saved.choices.filter(
        (choice) => route(choice) && reachOf().reachEnd(choice.decision) >= 0,
      ),
      reads: [],
      detours,
      exits: saved.exits.filter(
        (exit) =>
          route(exit) &&
          item(exit.index) &&
          all(exit.stack) &&
          all(exit.picks) &&
          (exit.offer === undefined || decisions[exit.offer] !== undefined),
      ),
      jumps: saved.jumps.filter(
        (jump) =>
          item(jump.from) &&
          item(jump.to) &&
          all(jump.picks, true) &&
          jump.detours.every(detour),
      ),
      ...(over === undefined || !item(over) ? {} : { over }),
      ...(asked === undefined || !route(asked) ? {} : { asked }),
    });
    for (const { from, to, turn } of saved.reads)
      for (let index = Math.max(0, from); index <= to && index < count; ) {
        if (visited.has(index)) reads.add(index, turn);
        index += 1;
      }
    if (whole() && saved.parked === undefined) return;
    const { at = cursor, picks } = saved.parked ?? {};
    parked = {
      record: { ...following, reads: reads.list(), parked: { at } },
      jumpsBehind,
      here:
        picks === undefined || !all(picks, true)
          ? null
          : { arrival: arrival.number, picks },
    };
    if (whole()) unpark();
    else keep(NOTHING_FOLLOWED);
  }

  /**
   * Play all routes was turned off: nothing is followed, and the picks the
   * detours changed go back. The record is kept for `unpark`.
   */
  function park(): void {
    const changed = new Set(
      following.detours.flatMap(({ picks }) =>
        picks.map(({ decision }) => decision),
      ),
    );
    const picks = [...changed].map((decision) => ({
      decision,
      route: lastPick.get(decision) ?? -1,
    }));
    parked = {
      record: {
        ...following,
        reads: reads.list(),
        parked: { at: anchorOf(currentScreen()) },
      },
      jumpsBehind,
      here: { arrival: arrival.number, picks },
    };
    endDetours();
    keep(NOTHING_FOLLOWED);
  }

  /**
   * Play all routes was turned on again. On the same screen what was being
   * followed goes on as it was. Elsewhere, or after a reload, it is followed
   * on from there; a choice whose reach is behind there was left with the
   * setting off, and is not gone back to.
   */
  function unpark(): void {
    const kept = parked;
    parked = null;
    if (kept === null) {
      keep({ ...NOTHING_FOLLOWED, ...askedHere() });
      reads.add(cursor, 0);
      return;
    }
    const {
      parked: { at },
      ...record
    } = kept.record;
    keep(record);
    jumpsBehind = kept.jumpsBehind;
    if (kept.here?.arrival === arrival.number) {
      putPicks(kept.here.picks);
      return;
    }
    dropDetours();
    const index = anchorOf(currentScreen());
    let { turn } = following;
    const choices: FollowedChoice[] = [];
    for (const choice of following.choices) {
      const end = reachOf().reachEnd(choice.decision);
      if (at <= end && index > end) continue;
      const route = lastPick.get(choice.decision) ?? choice.route;
      if (route === choice.route) choices.push(choice);
      else {
        turn += 1;
        choices.push({ ...choice, route, since: turn });
      }
    }
    const left = (decision: number) =>
      following.choices.some((choice) => choice.decision === decision) &&
      !choices.some((choice) => choice.decision === decision);
    following = {
      ...following,
      turn,
      reading: turn > following.turn ? turn : following.reading,
      choices,
      exits: following.exits.filter(({ decision }) => !left(decision)),
    };
    const { asked: _asked, ...here } = recordAt(index);
    keep({ ...here, jumps: [], ...askedHere() });
    reads.add(cursor, following.reading);
  }

  /**
   * The detours left where they stood, for a landing elsewhere: what they
   * read counts as unread, and their routes as unplayed.
   */
  function dropDetours(): void {
    const { detours } = following;
    if (detours.length === 0) return;
    for (const { decision, routes } of passNow())
      for (const route of routes)
        if (readAhead(detours, decision, route))
          unplayThisPass(decision, route);
    reads.cut(0, count, detours[0].since);
    following = { ...following, reading: detours[0].reading, detours: [] };
  }

  /**
   * Whether an end of a route of `decision` with nothing left to go back to
   * is only where a detour came to or was taken from, or something is still
   * left to read elsewhere: the pass does not start afresh there
   * (`afreshAtEnding`).
   */
  function stopsAside(decision: ResolvedDecision): boolean {
    return (
      working &&
      (asideEnded ||
        topDetour() !== null ||
        firstExit() !== null ||
        joinsUnread(decision.index) >= 0)
    );
  }

  /** Notes how to put back `map`'s entry at `key`, while `working`. */
  function noteUndo<K, V>(map: Map<K, V>, key: K): void {
    if (!working) return;
    const known = map.get(key);
    undo.push(() => {
      if (known === undefined) map.delete(key);
      else map.set(key, known);
    });
  }

  /** Notes how to put back what `decision` played this pass, as `noteUndo`. */
  function notePass(decision: number): void {
    if (!working) return;
    const known = passPlayed.get(decision);
    const before = known === undefined ? undefined : new Set(known);
    const exported = passExport;
    undo.push(() => {
      if (before === undefined) passPlayed.delete(decision);
      else passPlayed.set(decision, before);
      passExport = exported;
    });
  }

  /** Adds to a set of routes, noting how to take it back while `working`. */
  function addTo(set: Set<number>, value: number): void {
    if (set.has(value)) return;
    set.add(value);
    if (working) undo.push(() => set.delete(value));
  }

  function checkpoint(): Checkpoint {
    return {
      undo: undo.length,
      cursor,
      stack: [...stack],
      strays: new Set(strays),
      passBase,
      following,
      reads,
      jumpsBehind,
      skipping,
      skipArmed,
      spanSkip,
      spanSkipArm,
      skipReported,
    };
  }

  /** Puts the state back as it was at `mark`, taken in this `walkOn`. */
  function rollback(mark: Checkpoint): void {
    while (undo.length > mark.undo) undo.pop()?.();
    cursor = mark.cursor;
    openStack(mark.stack);
    strays = new Set(mark.strays);
    ({ passBase, following, reads, jumpsBehind } = mark);
    ({ skipping, skipArmed, spanSkip, spanSkipArm, skipReported } = mark);
    sound?.invalidate();
    pictures?.invalidate();
  }

  function openStack(frames: readonly ContextFrame[]): void {
    stack.length = 0;
    for (const { decision, route } of frames) stack.push({ decision, route });
  }

  /** The cursor to item `index`, the open routes its own, nothing shown. */
  function moveTo(index: number): void {
    cursor = index;
    noteStrays(index);
    noteBetweenAt(index);
  }

  function putPicks(picks: readonly PickChange[]): void {
    for (const { decision, route } of picks) setLastPick(decision, route);
  }

  /**
   * The routes open at item `index` with the last picks in force: a shared
   * span on the way is entered by a route picked last, whatever led in
   * before.
   */
  function openAround(index: number): Frame[] {
    let at = index;
    for (let depth = 0; depth <= 2 * decisions.length; depth += 1) {
      const holder = holderAt[at] ?? null;
      if (holder === null) break;
      if ("ref" in holder) {
        const key = spanKey(holder.ref);
        const led = enteredBy.get(key);
        if (led !== undefined && lastPick.get(led.decision) !== led.route) {
          noteUndo(enteredBy, key);
          enteredBy.delete(key);
        }
        at = decisions[holder.ref.decision].afterIndex;
      } else at = decisions[holder.frame.decision].afterIndex;
    }
    return framesAround(index, true);
  }

  /** The next item at or after `index` a step may do more at than go on. */
  function nextEvent(index: number): number {
    if (eventItems === null) {
      const found = new Set<number>([count - 1]);
      for (const decision of decisions) {
        found.add(decision.afterIndex);
        for (const { startIndex, endIndex } of [
          ...decision.routes,
          ...decision.shared,
        ]) {
          found.add(endIndex);
          if (startIndex > 0) found.add(startIndex - 1);
        }
      }
      eventItems = [...found].sort((a, b) => a - b);
    }
    let low = 0;
    for (let high = eventItems.length - 1; low < high; ) {
      const middle = (low + high) >> 1;
      if (eventItems[middle] < index) low = middle + 1;
      else high = middle;
    }
    return eventItems[low];
  }

  /** The story's own next step from the item under the cursor. */
  function storyStep(flow: Flow): Landing {
    landing = null;
    if (!fireDecision(flow)) {
      if (atRouteEnd()) handleRouteEnd(flow);
      else if (nothingFollows()) landing = { kind: "end" };
      else showItem(cursor + 1, flowTransition(flow), flow);
    }
    // Every one of them lands.
    return landing ?? { kind: "end" };
  }

  /**
   * The forward step of a story read by whole routes, with nothing shown
   * (header, "Whole routes"): from the item under the cursor, or by `first`,
   * through whatever is passed, to the item to show, the choice to open or
   * the end of the story. It leaves the cursor and the open routes there.
   *
   * A step that passed read content stops one item before what is new, so
   * the reader sees what leads up to it, unless it goes on from past a
   * choice's reach or back to where it had been.
   */
  function walkOn(flow: Flow, first?: () => void): Outcome {
    const shown = cursor;
    // Whether read items were passed since the last place worth showing.
    let passed = false;
    passesRead = false;
    let jump: JumpView | null = null;
    const item = (index: number, ahead = index): Outcome => ({
      kind: "item",
      index,
      flow,
      jump,
      ahead,
    });
    /** Shows where a detour begins; null where that is on show already. */
    const turnAside = (
      aside: Aside | FollowExit,
      to: Landing,
    ): Outcome | null => {
      passed = false;
      if (!("index" in aside)) {
        jump = goAside(aside);
        const { routes } = decisions[aside.decision];
        return cursor === shown
          ? null
          : item(cursor, routes[aside.route].startIndex);
      }
      if (!exitLeft(aside)) {
        // The step a route back took had it offer one of its own again.
        const exits = following.exits.filter((other) => other !== aside);
        following = { ...following, exits };
        return null;
      }
      jump = takeExit(aside, to.kind === "item" ? to.index : -1);
      if (aside.offer === undefined) return item(aside.index);
      return goBack(aside.offer, shown);
    };
    let start = first;
    // Finite whatever the manifest: each turn reads or passes something.
    const most = 1000 + 64 * (nextEventCount() + 1);
    for (let turns = 0; turns < most; turns += 1) {
      const mark = checkpoint();
      const from = cursor;
      const tests = testsAround(from);
      let to: Landing;
      if (start === undefined) to = storyStep(flow);
      else {
        landing = null;
        start();
        to = landing ?? { kind: "end" };
        start = undefined;
      }
      if (to.kind === "item") flow = to.flow;

      const aside = asideFrom(tests, from, to);
      if (aside !== null) {
        rollback(mark);
        const next = turnAside(aside, to);
        if (next !== null) return next;
        continue;
      }

      let left: Aside | FollowExit | null = null;
      let ahead = false;
      for (const choice of pastReach(to)) {
        if (nextAutoRoute(decisions[choice.decision]) >= 0) {
          // What was read already is looked through first, for the exit.
          ahead = to.kind === "item" && reads.turnOf(to.index) >= 0;
          if (ahead) break;
          noteExit(choice, to, from);
          return goBack(choice.decision, shown);
        }
        left = leftOf(choice);
        if (left !== null) break;
        closeReach(choice);
        if (passed) jump = onView(choice);
        passed = false;
      }
      // Not in the middle of a route: it is read out first.
      const inside =
        to.kind === "item" &&
        to.index === from + 1 &&
        stack.length > 0 &&
        stack.length === mark.stack.length;
      if (!ahead && !inside) left ??= exitBehind(to);
      if (left !== null) {
        rollback(mark);
        const next = turnAside(left, to);
        if (next !== null) return next;
        continue;
      }

      if (to.kind === "stop") {
        const closing = closesNext();
        if (closing >= 0) {
          rollback(mark);
          start = () => {
            openStack(framesAround(decisions[closing].afterIndex));
            closeIfPureAndComplete(decisions[closing], flow, true);
          };
          continue;
        }
        const again = againAfter(to, from, shown);
        if (again?.kind === "choice") {
          left = exitBehind(again);
          if (left === null) return again;
          rollback(mark);
          const next = turnAside(left, again);
          if (next !== null) return next;
          continue;
        }
      }
      const detour = topDetour();
      if (
        detour !== null &&
        (to.kind === "stop" ||
          to.kind === "end" ||
          followedChoices(true).length === 0) &&
        leavesDetour(detour, to)
      ) {
        noteExit(detour, to, from);
        endDetour(detour);
        asideEnded = true;
        passesRead = true;
        disarmSpan();
        jump = onView(detour);
        passed = false;
        continue;
      }
      if (to.kind === "stop" || to.kind === "end") {
        // Nothing here goes on. What a route now closed was to read is read
        // first, then the story goes on from where a reading left it.
        for (const choice of followedChoices(false)) {
          left = leftOf(choice);
          if (left !== null) break;
        }
        left ??= firstExit();
        if (left !== null) {
          rollback(mark);
          const next = turnAside(left, to);
          if (next !== null) return next;
          continue;
        }
        const joining =
          to.kind === "stop" ? joinsUnread(to.frame.decision) : -1;
        if (joining >= 0) {
          rollback(mark);
          start = () => {
            openStack(framesAround(decisions[joining].afterIndex));
            join(decisions[joining], flow);
          };
          continue;
        }
        if (passed) {
          rollback(mark);
          // Come round to the item on show, there is nothing more.
          if (cursor !== shown) return item(cursor);
        }
        return { kind: "over" };
      }

      if (to.kind === "choice") {
        if (
          passed &&
          to.via === -1 &&
          from === decisions[to.decision].afterIndex
        ) {
          rollback(mark);
          return item(cursor);
        }
        return to;
      }
      const { reading } = following;
      // With the setting off, or in a route the reader picked again, only
      // what a detour read out of its turn is.
      const inFull =
        !settings.skipReadGoingBack || latestChoice()?.again === true;
      const passes = (turn: number): boolean =>
        passesRead || ahead || (inFull ? turn > reading : turn !== reading);
      const readIn = reads.turnOf(to.index);
      if (readIn < 0 || !passes(readIn)) {
        if (!passed) return item(to.index);
        rollback(mark);
        return item(cursor, to.index);
      }
      // Read before this route: on to the next item anything happens at.
      cursor = Math.min(nextEvent(to.index), reads.readTo(to.index, passes));
      if (spanSkipArm) passesRead = true;
      skipArmed = mark.skipArmed;
      spanSkipArm = false;
      passed = true;
      jump ??= partView();
    }
    return { kind: "over" };
  }

  function nextEventCount(): number {
    nextEvent(0);
    return eventItems?.length ?? 0;
  }

  /** A test's route to read out of its turn, with the picks it needs. */
  interface Aside {
    readonly decision: number;
    readonly route: number;
    readonly picks: readonly PickChange[];
    /** The choice whose part it is; -1 for no choice's. */
    readonly choice: number;
  }

  /** The decisions whose routes or spans hold item `index`, inner first. */
  function holdersOf(index: number): number[] {
    const found: number[] = [];
    let at = index;
    for (let depth = 0; depth <= 2 * decisions.length; depth += 1) {
      const holder = holderAt[at] ?? null;
      if (holder === null) break;
      const decision =
        "frame" in holder ? holder.frame.decision : holder.ref.decision;
      found.push(decision);
      at = decisions[decision].afterIndex;
    }
    return found;
  }

  /** Those of them a route of theirs holds it in, not a shared span. */
  function routesOver(index: number): number[] {
    return holdersOf(index).filter((at) =>
      decisions[at].routes.some(
        (route) => index >= route.startIndex && index <= route.endIndex,
      ),
    );
  }

  /**
   * The answered tests item `index` is in, innermost first: the one firing
   * there, and those whose routes or spans hold it.
   */
  function testsAround(index: number): number[] {
    const found: number[] = [];
    const fires = relevantDecision(index);
    if (fires >= 0) found.push(fires);
    for (const at of holdersOf(index)) if (at !== fires) found.push(at);
    return found.filter((at) => isAnswered(decisions[at]));
  }

  /**
   * The test's route to turn aside to as the story steps from item `from`
   * to `to`: one of a test being left (`tests`, those around `from`) that
   * no route of any choice comes to, or one the step leaves behind that is
   * a part of a route read already and that no reading still to come has.
   */
  function asideFrom(
    tests: readonly number[],
    from: number,
    to: Landing,
  ): Aside | null {
    const leaves = (test: number): boolean => {
      const { afterIndex } = decisions[test];
      const end = regionEnds[test];
      if (to.kind === "item") return to.index <= afterIndex || to.index > end;
      if (to.kind !== "choice") return true;
      const at = decisions[to.decision].afterIndex;
      return at <= afterIndex || at > end;
    };
    let last = from;
    for (const test of tests) {
      if (!leaves(test)) continue;
      last = Math.max(last, regionEnds[test]);
      const { routes } = decisions[test];
      for (let route = 0; route < routes.length; route += 1) {
        if (routes[route].filler === true || isPassPlayed(test, route))
          continue;
        if (reachOf().readWith(test, route).length === 0)
          return { decision: test, route, picks: [], choice: -1 };
      }
    }
    if (to.kind === "item") last = to.index - 1;
    if (to.kind === "end") last = count;
    if (to.kind === "choice") {
      if (decisions[to.decision].afterIndex === from) return null;
      last = regionEnds[to.decision];
    }
    const near = reachOf().choicesIn(from, last);
    if (near.size === 0) return null;
    for (const { decision } of following.choices) {
      if (!near.has(decision)) continue;
      const found = partLeft(reachOf().partsOf(decision), from, last, -1);
      if (found !== null) return found;
    }
    return null;
  }

  /**
   * The first of `parts` (ascending by `regionEnd`) whose test ends from
   * item `from` to item `last` and that is to be read now: its test was met
   * this pass, a choice's route it is a part of was read, and no route
   * still to be read has it. `closing` is a choice with none left, or -1.
   */
  function partLeft(
    parts: readonly TestRoute[],
    from: number,
    last: number,
    closing: number,
  ): Aside | null {
    for (let at = firstFrom(parts, from); at < parts.length; at += 1) {
      const { decision, route, regionEnd } = parts[at];
      if (regionEnd > last) break;
      if (decisions[decision].routes[route].filler === true) continue;
      if (isPassPlayed(decision, route) || !metThisPass(decision)) continue;
      const uses = reachOf().readWith(decision, route);
      if (uses.some((use) => stillToCome(use, closing))) continue;
      const use = uses.find((use) => isPassPlayed(use.choice, use.route));
      if (use === undefined) continue;
      const picks = use.needs.map(({ decision: at, routes }) => {
        const now = lastPick.get(at) ?? -1;
        const read = routes.find((route) => wasRead(at, route));
        return {
          decision: at,
          route: routes.includes(now) ? now : (read ?? routes[0]),
        };
      });
      const { choice } = use;
      return {
        decision,
        route,
        picks: [{ decision: choice, route: use.route }, ...picks],
        choice,
      };
    }
    return null;
  }

  /** Whether a route was read this pass, its decision since entered afresh too. */
  function wasRead(decision: number, route: number): boolean {
    const { startIndex } = decisions[decision].routes[route];
    return isPassPlayed(decision, route) || reads.turnOf(startIndex) >= 0;
  }

  /**
   * Whether a reading still to come may bring the picks of `use`: one of
   * them is still to be made, and none is out of reach.
   */
  function stillToCome(use: PartOf, closing: number): boolean {
    let later = false;
    const picks = [{ decision: use.choice, routes: [use.route] }, ...use.needs];
    for (const { decision, routes } of picks) {
      if (routes.some((route) => wasRead(decision, route))) continue;
      if (!routes.some((route) => comesLater(decision, route, closing)))
        return false;
      later = true;
    }
    return later;
  }

  /** Whether route `route` of `at`, not read yet, may be this pass. */
  function comesLater(at: number, route: number, closing: number): boolean {
    const decision = decisions[at];
    if (decision.routes[route].filler === true) return false;
    if (metThisPass(at))
      return followedNow(at) !== null || (!isWhole(decision) && at !== closing);
    return followedChoices(false).some((choice) => choice.decision !== closing);
  }

  /** What is left to read of a choice whose every route was. */
  function leftOf({ decision }: FollowedChoice): Aside | null {
    return partLeft(reachOf().partsOf(decision), 0, count, decision);
  }

  /**
   * Begins a detour to `aside` from the item under the cursor: the picks
   * it needs in force, the cursor on its test's `after` item.
   */
  function goAside(aside: Aside): JumpView {
    const before = new Map<number, number>();
    const put = (decision: number, route: number): void => {
      if (!before.has(decision))
        before.set(decision, lastPick.get(decision) ?? -1);
      setLastPick(decision, route);
    };
    const at = cursor;
    const left = openFrames();
    for (const { decision, route } of aside.picks) put(decision, route);
    const { afterIndex } = decisions[aside.decision];
    const frames = openAround(afterIndex);
    for (const { decision, route } of frames) put(decision, route);
    before.set(aside.decision, lastPick.get(aside.decision) ?? -1);
    openStack(frames);
    const turn = following.turn + 1;
    following = {
      ...following,
      turn,
      reading: turn,
      detours: [
        ...following.detours,
        {
          decision: aside.decision,
          route: aside.route,
          since: turn,
          reading: following.reading,
          picks: [...before].map(([decision, route]) => ({ decision, route })),
          at,
          stack: left,
        },
      ],
    };
    moveTo(afterIndex);
    const { picks } = aside;
    if (picks.length === 0) return jumpView("test", aside);
    const changed = picks.find(
      ({ decision, route }) => before.get(decision) !== route,
    );
    return changed === undefined
      ? jumpView("part", picks[0])
      : jumpView("pick", changed);
  }

  /** Ends the innermost detour: back at the step it was taken from. */
  function endDetour(detour: FollowDetour): void {
    const { reading } = detour;
    const detours = following.detours.slice(0, -1);
    following = { ...following, reading, detours };
    putPicks(detour.picks);
    openStack(detour.stack);
    noteLeads();
    moveTo(detour.at);
  }

  /** The picks the detours changed put back, for a jump out of them. */
  function endDetours(): void {
    for (const { picks } of [...following.detours].reverse()) putPicks(picks);
    const reading = following.detours[0]?.reading ?? following.reading;
    following = { ...following, reading, detours: [] };
  }

  /** The decisions open or around where a step lands, and what led to them. */
  function ledHere(to: Landing): Set<number> {
    const around = new Set(openFrames().map((frame) => frame.decision));
    if (to.kind === "item")
      for (const at of holdersOf(to.index)) around.add(at);
    for (const open of [...around])
      for (const at of ledThrough(open)) around.add(at);
    return around;
  }

  /** The decisions a reading came through to `decision`, inner first. */
  function ledThrough(decision: number): number[] {
    const found: number[] = [];
    let at = ledFrom(decisions[decision]);
    for (let depth = 0; at >= 0 && depth <= 2 * decisions.length; depth += 1) {
      found.push(at);
      at = ledFrom(decisions[at]);
    }
    return found;
  }

  /**
   * Whether going back to `choice` would leave `decision` for good, as far
   * as is known: it was come to through the choice or a test of it, or in
   * another route of a decision than the one the choice is in.
   */
  function leftBy(decision: number, choice: number): boolean {
    const tests = reachOf().testsOf(choice);
    const { afterIndex } = decisions[choice];
    return ledThrough(decision).some((at) => {
      if (at === choice || tests.includes(at)) return true;
      const holds = decisions[at].routes.findIndex(
        (route) =>
          afterIndex >= route.startIndex && afterIndex <= route.endIndex,
      );
      return holds >= 0 && holds !== lastPick.get(at);
    });
  }

  /**
   * The followed choices the step to `to` goes past the reach of, the one
   * ending first first, of two ending together the one made last. A decision
   * offered again goes past those in its routes that end there, and past
   * any whose last test is behind; one with a route left that holds a test
   * keeps the choice in reach, wherever its other routes stand.
   */
  function pastReach(to: Landing): FollowedChoice[] {
    if (to.kind === "stop") return [];
    const { reachEnd, testsOf } = reachOf();
    /**
     * Whether a decision around has routes yet to be offered that no other
     * route of `choice` may come to (it stands in the one being read, or in
     * a test's), or one that holds a test of it.
     */
    const ahead = (choice: number, offered = -1): boolean => {
      const within = (index: number, route: ResolvedRoute) =>
        index >= route.startIndex && index <= route.endIndex;
      const around = ledHere(to);
      if (offered >= 0) around.add(offered);
      const end = reachEnd(choice);
      return [...around].some((at) => {
        const decision = decisions[at];
        if (isWhole(decision)) return false;
        const { afterIndex } = decision;
        const begun = decision.routes[lastPick.get(at) ?? -1]?.startIndex ?? 0;
        // In a route past the reach, offered since the reach was in it.
        if (
          offered < 0 &&
          begun > end &&
          afterIndex <= end &&
          afterIndex > decisions[choice].afterIndex
        )
          return true;
        if (nextAutoRoute(decision) < 0) return false;
        if (leftBy(at, choice)) return true;
        return decision.routes.some(
          (route, routeIdx) =>
            !isPassPlayed(at, routeIdx) &&
            testsOf(choice).some((test) =>
              within(decisions[test].afterIndex, route),
            ),
        );
      });
    };
    // Where a choice past its reach still waits on one of those, so does any
    // made before it: reading goes on in the later one's route.
    let waits = -1;
    if (to.kind === "item")
      for (const { decision, first } of followedChoices(true))
        if (first > waits && to.index > reachEnd(decision) && ahead(decision))
          waits = first;
    return followedChoices(true)
      .filter(({ decision, first }) => {
        const end = reachEnd(decision);
        if (to.kind === "end") return true;
        if (to.kind === "item") return to.index > end && first > waits;
        const { afterIndex } = decisions[to.decision];
        if (end > regionEnds[to.decision]) return false;
        if (afterIndex < decisions[decision].afterIndex) return true;
        return to.via !== -1 && !ahead(decision, to.decision);
      })
      .sort(
        (a, b) =>
          reachEnd(a.decision) - reachEnd(b.decision) || b.first - a.first,
      );
  }

  /** Notes that reading went past a choice's reach with no route left. */
  function closeReach(closed: FollowedChoice): void {
    const choices = following.choices.map((choice) =>
      choice === closed ? { ...choice, done: true as const } : choice,
    );
    following = { ...following, choices };
  }

  /**
   * Whether pure choice `at`, its routes all read, closes onto an item of
   * the route holding it that is not read yet.
   */
  function closesUnread(at: number): boolean {
    const decision = decisions[at];
    return (
      decision.continuingRoute < 0 &&
      closesInside(decision) &&
      nextAutoRoute(decision) < 0 &&
      reads.turnOf(regionEnd(decision) + 1) < 0
    );
  }

  /**
   * The pure choice to close where a route that reads on no further ends
   * (`closesUnread`), -1 for none: the first on the way out through what led
   * there, unless one before it has a route left.
   */
  function closesNext(): number {
    const top = stack[stack.length - 1]?.decision;
    if (top === undefined) return -1;
    for (const at of [top, ...ledThrough(top)]) {
      if (isWhole(decisions[at])) continue;
      if (nextAutoRoute(decisions[at]) >= 0) return -1;
      if (closesUnread(at)) return at;
    }
    return -1;
  }

  /**
   * The decision, its routes all read, whose join is still to be come to
   * where a route of decision `ended` that reads on no further ends, as
   * after a jump back into it; -1 for none: the first on the way out. That
   * is a join no reading came to, or that only one before the route of a
   * choice being followed did, with more of that choice's reach past it.
   */
  function joinsUnread(ended: number): number {
    const toCome = (join: number): boolean => {
      const turn = reads.turnOf(join);
      return (
        turn < 0 ||
        followedChoices(false).some(
          ({ decision, since }) =>
            turn < since &&
            decisions[decision].afterIndex < join &&
            join <= reachOf().reachEnd(decision),
        )
      );
    };
    return (
      [ended, ...ledThrough(ended)].find(
        (at) =>
          decisions[at].continueAt >= 0 &&
          (isAnswered(decisions[at]) || nextAutoRoute(decisions[at]) < 0) &&
          toCome(decisions[at].continueAt),
      ) ?? -1
    );
  }

  /** Whether the step to `to` ends a detour, back to where it left. */
  function leavesDetour(detour: FollowDetour, to: Landing): boolean {
    if (to.kind === "stop" || to.kind === "end") return true;
    // One around that is not done: read content on the way ends there.
    const held = to.kind === "item" ? routesOver(to.index) : [];
    const asks = (since: number): boolean =>
      [...ledHere(to)].some(
        (at) =>
          !held.includes(at) &&
          !isWhole(decisions[at]) &&
          (nextAutoRoute(decisions[at]) >= 0 || closesUnread(at)) &&
          reads.turnOf(decisions[at].afterIndex) >= since,
      );
    if (detour.exit !== undefined) {
      if (to.kind === "choice") {
        const { afterIndex } = decisions[to.decision];
        return to.via !== -1 && reads.turnOf(afterIndex) < detour.since;
      }
      const { index } = to;
      if (asks(0)) return false;
      return (
        readBefore(index) ||
        (detour.exit >= 0 && index >= detour.exit) ||
        following.exits.some(
          (exit) =>
            exitLeft(exit) &&
            index >=
              (exit.offer === undefined
                ? exit.index
                : regionEnds[exit.offer] + 1),
        )
      );
    }
    const open =
      to.kind === "choice"
        ? framesAround(decisions[to.decision].afterIndex)
        : stack;
    return (
      detour.entered === true &&
      !open.some(
        (frame) =>
          frame.decision === detour.decision && frame.route === detour.route,
      ) &&
      !asks(detour.since)
    );
  }

  /**
   * Notes what the step from item `from` to `to` would go on to, where that
   * is not read (`FollowExit`), as `turned` turns the reading back.
   */
  function noteExit(turned: ContextFrame, to: Landing, from: number): void {
    const { decision } = turned;
    const route = lastPick.get(decision) ?? turned.route;
    let exit = null;
    if (to.kind === "item" && reads.turnOf(to.index) < 0)
      exit = { index: to.index };
    if (to.kind === "choice" && nextAutoRoute(decisions[to.decision]) >= 0)
      exit = { index: from, offer: to.decision };
    if (exit === null) return;
    const { index, offer } = exit as { index: number; offer?: number };
    const known = following.exits.find((other) =>
      offer === undefined
        ? other.offer === undefined && other.index === index
        : other.offer === offer,
    );
    if (known !== undefined && exitLeft(known)) return;
    const frames = openFrames();
    following = {
      ...following,
      exits: [
        ...following.exits.filter((other) => other !== known),
        {
          decision,
          route,
          ...exit,
          stack: frames,
          picks: [...frames, { decision, route }],
        },
      ],
    };
  }

  /** Whether an exit still leads to something no reading has come to. */
  function exitLeft({ index, offer }: FollowExit): boolean {
    return offer === undefined
      ? reads.turnOf(index) < 0
      : nextAutoRoute(decisions[offer]) >= 0;
  }

  /** The first exit left, or null. */
  function firstExit(): FollowExit | null {
    return following.exits
      .filter(exitLeft)
      .reduce<FollowExit | null>(
        (best, exit) =>
          best === null || exit.index < best.index ? exit : best,
        null,
      );
  }

  /**
   * The first exit left that the step to item `to`, or to `to` offered
   * again, leaves behind for good, or null: nothing being followed has a
   * route left, and no decision around one that may yet come to it, which
   * none does where the exit stands in a route of its own already read.
   */
  function exitBehind(to: Landing): FollowExit | null {
    if (topDetour() !== null) return null;
    const exit = firstExit();
    if (exit === null) return null;
    const { index } = exit;
    let around: number[];
    if (to.kind === "item") {
      if (index >= to.index || followedChoices(false).length > 0) return null;
      around = holdersOf(to.index);
    } else {
      if (to.kind !== "choice" || to.via === -1) return null;
      const { afterIndex } = decisions[to.decision];
      if (index <= afterIndex || index > regionEnds[to.decision]) return null;
      around = [to.decision, ...holdersOf(afterIndex)];
      for (const { decision } of followedChoices(false)) around.push(decision);
    }
    const open = around.some((at) => {
      const decision = decisions[at];
      if (decision.afterIndex >= index || nextAutoRoute(decision) < 0)
        return false;
      if (isAnswered(decision)) return false;
      return !decision.routes.some(
        (route, routeIdx) =>
          index >= route.startIndex &&
          index <= route.endIndex &&
          isPassPlayed(at, routeIdx),
      );
    });
    return open ? null : exit;
  }

  /**
   * Goes on from `exit`, as a detour from the item under the cursor, whose
   * own step goes to item `until` (-1 for none).
   */
  function takeExit(exit: FollowExit, until: number): JumpView {
    const at = cursor;
    const left = openFrames();
    const picks = exit.picks.map(({ decision }) => ({
      decision,
      route: lastPick.get(decision) ?? -1,
    }));
    putPicks(exit.picks);
    openStack(exit.stack);
    noteLeads();
    const turn = following.turn + 1;
    const { decision, route } = exit;
    following = {
      ...following,
      turn,
      reading: turn,
      detours: [
        ...following.detours,
        {
          decision,
          route,
          since: turn,
          reading: following.reading,
          entered: true,
          exit: until,
          picks,
          at,
          stack: left,
        },
      ],
    };
    moveTo(exit.index);
    return jumpView("on", exit);
  }

  /** The step into a shared span is not taken, so its burst is not either. */
  function disarmSpan(): void {
    if (spanSkipArm) skipArmed = false;
    spanSkipArm = false;
  }

  /**
   * Back to `decision`, whose routes are not all read, from item `shown`:
   * its choice screen as a route going back offers it (`BACK_VIA`), or with
   * `via` as the end of its own route does.
   */
  function goBack(decision: number, shown: number, via = BACK_VIA): Outcome {
    disarmSpan();
    const { afterIndex } = decisions[decision];
    const route = lastPick.get(decision);
    const frames = openAround(afterIndex);
    putPicks(frames);
    openStack(frames);
    return {
      kind: "choice",
      decision,
      via,
      auto: true,
      back: route === undefined ? null : { decision, route },
      over: via === BACK_VIA ? shown : undefined,
    };
  }

  /**
   * Where a route that reads on no further (`stop`) goes back to, or null
   * where no choice is left to: the decision it is a route of; the one it
   * says it goes back to; the choices the tests around it read, the latest
   * made first; then whichever other choice was made last, one around it or
   * one being followed. In a detour, only those met in it.
   */
  function againAfter(
    stop: Landing & { kind: "stop" },
    from: number,
    shown: number,
  ): Outcome | null {
    const left = (decision: number) => nextAutoRoute(decisions[decision]) >= 0;
    const detour = topDetour();
    const around = new Set<number>();
    for (const { decision } of framesAround(from))
      for (const at of [decision, ...ledThrough(decision)]) around.add(at);
    const inside =
      detour === null
        ? [...around]
        : [...around].filter(
            (at) => reads.turnOf(decisions[at].afterIndex) >= detour.since,
          );
    const own =
      stop.via < decisions[stop.frame.decision].routes.length
        ? stop.frame.decision
        : (spanAt[from]?.decision ?? stop.frame.decision);
    const asked = (decision: number) => !isAnswered(decisions[decision]);
    const latest = (found: readonly number[]): number =>
      found
        .filter(left)
        .reduce(
          (best, at) =>
            best < 0 || decisions[at].afterIndex > decisions[best].afterIndex
              ? at
              : best,
          -1,
        );
    /** The followed choice made last of those with a route left, or -1. */
    const latestMade = (which: (decision: number) => boolean): number =>
      followedChoices(true)
        .filter(({ decision }) => left(decision) && which(decision))
        .reduce((best, at) => (at.first > best.first ? at : best), {
          decision: -1,
          first: -1,
        }).decision;
    if (inside.includes(own) && asked(own) && left(own)) {
      // A choice made in the route that ends is followed to its end first.
      const inner = latestMade((at) => ledThrough(at).includes(own));
      if (inner >= 0) return goBack(inner, shown);
      return goBack(
        own,
        shown,
        from === shown && stop.returnTo === undefined ? stop.via : BACK_VIA,
      );
    }
    const { returnTo } = stop;
    if (
      returnTo !== undefined &&
      inside.includes(returnTo) &&
      asked(returnTo) &&
      left(returnTo)
    ) {
      // One made on the way from there is read out first.
      const inner = latest(
        inside.filter((at) => asked(at) && ledThrough(at).includes(returnTo)),
      );
      return goBack(inner >= 0 ? inner : returnTo, shown);
    }
    for (const test of testsAround(from)) {
      const roots = reachOf().testedBy(test);
      const read = latestMade((at) => roots.includes(at));
      if (read < 0) continue;
      // One without tests in that choice's route is read out first.
      const inner = latest(
        inside.filter((at) => !isWhole(decisions[at]) && leftBy(at, read)),
      );
      return goBack(inner >= 0 ? inner : read, shown);
    }
    const choices = followedChoices(true).map(({ decision }) => decision);
    const other = latest([...choices, ...inside.filter(asked)]);
    return other < 0 ? null : goBack(other, shown);
  }

  /** What to say of a jump of kind `kind` for a route (`JumpView`). */
  function jumpView(kind: JumpView["kind"], frame: ContextFrame): JumpView {
    const decision = decisions[frame.decision];
    const { read, count } = routesRead(decision);
    const own = isPassPlayed(decision.index, frame.route) ? 0 : 1;
    return Object.freeze({
      kind,
      decisionId: decision.id,
      routeId: decision.routes[frame.route].id,
      nth: read + own,
      of: count,
    });
  }

  /** The choice whose route is being read: the last a route was picked at. */
  function latestChoice(): FollowedChoice | null {
    const { choices } = following;
    return choices.reduce<FollowedChoice | null>(
      (best, at) => (best === null || at.since > best.since ? at : best),
      null,
    );
  }

  function partView(): JumpView | null {
    const choice = latestChoice();
    return choice === null ? null : jumpView("part", choice);
  }

  function onView(frame: ContextFrame | null): JumpView | null {
    return frame === null ? null : jumpView("on", frame);
  }

  /** What `goForward` would come to from here; it changes nothing. */
  function peek(): Outcome {
    const mark = beginWalk();
    const next = walkOn("read");
    rollback(mark);
    endWalk();
    return next;
  }

  /**
   * Starts a walk with nothing shown, from the item or choice on show: one
   * the wheel walked to is read on from (`recordAt`).
   */
  function beginWalk(): Checkpoint {
    const mark = checkpoint();
    if (passBase !== null) {
      keep(walkedRecord(anchorOf(currentScreen())));
      passBase = null;
    }
    working = true;
    picksBefore = new Map();
    return mark;
  }

  function endWalk(): void {
    working = false;
    passesRead = false;
    asideEnded = false;
    undo = [];
  }

  /**
   * Leaves the item under the cursor in a story read by whole routes
   * (`walkOn`), and shows where that comes to. `first` is the step to take
   * in place of the story's own.
   */
  function goForward(flow: Flow, first?: () => void): void {
    const shown = cursor;
    const mark = beginWalk();
    const { reading, detours } = following;
    const next = walkOn(flow, first);
    if (
      flow === "skip" &&
      !settings.skipAll &&
      next.kind === "item" &&
      !visited.has(next.index)
    ) {
      rollback(mark); // skip never reveals
      endWalk();
      exitSkip();
      emit();
      return;
    }
    endWalk();
    if (next.kind === "over") {
      rollbackPlace(mark);
      following = { ...following, over: cursor };
      settled = true;
      if (skipping) {
        skipping = false;
        beginItem();
      }
      emit();
      return;
    }
    if (next.kind === "choice") {
      const { decision, via, auto, back, over } = next;
      cursor = over ?? cursor;
      openChoice(decision, via, auto, back, over);
      return;
    }
    if (next.jump === null) cursor = shown;
    else {
      const picks: PickChange[] = [];
      for (const [decision, route] of picksBefore)
        if ((lastPick.get(decision) ?? -1) !== route)
          picks.push({ decision, route });
      // The test to be answered from there takes another route on each side.
      const test = relevantDecision(next.index);
      if (
        test >= 0 &&
        decisions[test].follows >= 0 &&
        !picks.some(({ decision }) => decision === test)
      )
        picks.push({ decision: test, route: lastPick.get(test) ?? -1 });
      const link = { from: shown, to: next.index, reading, picks, detours };
      following = {
        ...following,
        jumps: [...following.jumps, link].slice(-JUMPS_KEPT),
      };
      jumpsBehind = following.jumps.length;
      jumpNext = next.jump;
    }
    showItem(next.index, flowTransition(next.flow), next.flow);
  }

  /** The screen on show again, where the story is over. */
  function rollbackPlace(mark: Checkpoint): void {
    openStack(mark.stack);
    moveTo(mark.cursor);
  }

  /**
   * An item was shown by reading, a jump or a restore: the story is not
   * over, an exit there has been taken, and with no choice being followed
   * and none around the item, what was read before matters no more.
   */
  function readOn(): void {
    const { over, ...rest } = following;
    if (over !== undefined) following = rest;
    if (
      stack.length > 0 ||
      following.detours.length > 0 ||
      following.exits.some(exitLeft) ||
      following.choices.some((choice) => choice.done !== true)
    )
      return;
    if (following.choices.length + following.exits.length > 0)
      following = { ...following, choices: [], exits: [] };
    reads = createReadRuns([]);
    reads.add(cursor, following.reading);
  }

  /**
   * Route `routeIdx` of `decision` is entered from its choice screen: a
   * followed choice's begins a turn. One played already this pass is the
   * reader's own pick, and plays again in full, to the choice's last effect.
   */
  function followFrom(
    decision: ResolvedDecision,
    routeIdx: number,
    walked: Frame | null,
  ): void {
    if (!whole()) return;
    const { afterIndex, index } = decision;
    if (passBase !== null)
      keep(walkedRecord(anchorOf(itemScreen(cursor)), walked));
    const { asked: _, ...before } = following;
    following = before;
    const again = isPassPlayed(index, routeIdx);
    if (again) rereads(index, routeIdx);
    const jumps = following.jumps.filter((jump) => jump.to <= afterIndex);
    following = { ...following, jumps };
    jumpsBehind = jumps.length;
    if (reachOf().reachEnd(index) < 0) return;
    const known = followedNow(index) !== null;
    beginRoute(index, routeIdx, again);
    if (known && !again)
      jumpNext = jumpView("route", { decision: index, route: routeIdx });
  }

  /** A route is read again from its start, and the choices in it made again. */
  function rereads(decision: number, route: number): void {
    const { startIndex, endIndex } = decisions[decision].routes[route];
    reads.cut(startIndex, endIndex);
    const choices = following.choices.filter(({ decision: at }) => {
      const { afterIndex } = decisions[at];
      return afterIndex < startIndex || afterIndex > endIndex;
    });
    following = { ...following, choices };
  }

  /** A route of followed choice `decision` begins to be read. */
  function beginRoute(decision: number, route: number, again = false): void {
    const known = followedNow(decision);
    const turn = following.turn + 1;
    following = {
      ...following,
      turn,
      reading: turn,
      choices: [
        ...following.choices.filter((choice) => choice.decision !== decision),
        {
          decision,
          route,
          first: known?.first ?? turn,
          since: turn,
          ...(again ? { again } : {}),
        },
      ],
    };
  }

  /**
   * A jump lands in the routes now open, with the record `kept` of what is
   * before the landing: each followed choice around it is read from there.
   */
  function landIn(kept: FollowRecord): void {
    keep({
      ...kept,
      jumps: [],
      ...askedHere(),
    });
    for (const { decision, route } of stack) {
      if (reachOf().reachEnd(decision) < 0) continue;
      if (followedNow(decision)?.route !== route) beginRoute(decision, route);
    }
  }

  /**
   * "Return to main route" at a followed choice: no more of its routes are
   * read, and the story goes on from where one of them left it, else from
   * where the choice's routes join.
   */
  function leaveFollowed(decision: ResolvedDecision): void {
    const known = followedNow(decision.index);
    if (known !== null) closeReach(known);
    goForward("read", () => {
      const exit = following.exits.find(
        (exit) =>
          exit.decision === decision.index &&
          exit.offer === undefined &&
          exitLeft(exit),
      );
      if (exit === undefined) {
        join(decision, "read");
        return;
      }
      putPicks(exit.picks);
      openStack(exit.stack);
      showItem(exit.index, "advance", "read");
    });
  }

  /**
   * The wheel's step across a jump reading made, or null where it made none
   * here: back from the item it landed on to the one it left, and forward
   * again, the picks and detours those of the side come to.
   */
  function jumpStep(here: Screen, direction: -1 | 1): Screen | null {
    if (here.kind !== "item" || !whole()) return null;
    const at = direction < 0 ? jumpsBehind - 1 : jumpsBehind;
    const jump = following.jumps[at];
    if (jump === undefined) return null;
    if ((direction < 0 ? jump.to : jump.from) !== here.index) return null;
    const crossed = {
      from: jump.from,
      to: jump.to,
      reading: following.reading,
      picks: jump.picks.map(({ decision }) => ({
        decision,
        route: lastPick.get(decision) ?? -1,
      })),
      detours: following.detours,
    };
    // A route read out of turn that is left has the routes it went back from
    // as the lead into their spans again (`noteLeads`, as `showScreen` does).
    const left = following.detours.find(
      ({ since }) => !jump.detours.some((detour) => detour.since === since),
    );
    leaveReading();
    if (left !== undefined) openStack(left.stack);
    putPicks(jump.picks);
    following = {
      ...following,
      reading: jump.reading,
      detours: jump.detours,
      jumps: following.jumps.map((other, n) => (n === at ? crossed : other)),
    };
    jumpsBehind += direction;
    const screen = itemScreen(direction < 0 ? jump.from : jump.to);
    if (!timedScreen(screen)) return screen;
    return direction < 0 ? seenBehind(screen) : seenAhead(screen);
  }

  /** Leave skip mode; the current item restarts under its normal hold. */
  function exitSkip(): void {
    skipping = false;
    beginItem();
  }

  /** Routes played so far of one decision, creating the set on demand. */
  function playedOf(decisionIndex: number): Set<number> {
    let set = played.get(decisionIndex);
    if (set === undefined) {
      set = new Set<number>();
      played.set(decisionIndex, set);
    }
    return set;
  }

  /**
   * The route row's seen mark (docs/plan.md Phase 16, Branches): the route was
   * PLAYED — `enterRoute` put the reader inside it, from `choose()` or a
   * play-all auto-pick. Deliberately NOT `visited` ∩ span: a bookmark or a
   * restored position can land inside a span the reader never chose, which
   * would then read as a route the reader took — exactly what the Phase 16
   * report rules out. `visited` stays the source for ITEM marks (skip,
   * bookmarks, the frontier resume); the row mark is play.
   */
  function isPlayed(decisionIndex: number, routeIdx: number): boolean {
    return played.get(decisionIndex)?.has(routeIdx) === true;
  }

  /** Whether the route has been entered in this pass (`passPlayed`). */
  function isPassPlayed(decisionIndex: number, routeIdx: number): boolean {
    return passPlayed.get(decisionIndex)?.has(routeIdx) === true;
  }

  /** Routes completed so far of one decision, creating the set on demand. */
  function completedOf(decisionIndex: number): Set<number> {
    let set = completed.get(decisionIndex);
    if (set === undefined) {
      set = new Set<number>();
      completed.set(decisionIndex, set);
    }
    return set;
  }

  /**
   * The route `playAllRoutes` picks next: the shortest route not yet
   * played THIS PASS (fewest items, manifest order on a tie), with the
   * continuing route held last so the alternates each get their play before
   * the story leaves the decision (docs/plan.md Phase 18). -1 when every
   * route has played this pass — which is also the all-played rule's test
   * (`closeIfPureAndComplete`). Never the return row, and never a filler
   * route going back to an enclosing decision (`returnTo` with `filler`,
   * since 1.19.0; every route going back in 1.18.0): it holds only its
   * choice's line, so a decision whose only routes unplayed this pass are
   * filler counts as all played. Under Play all routes a route going back
   * with content of its own comes first, before every other route of the
   * decision (the shortest of them first): it leaves the route holding
   * the decision unplayed (`returnToChoice`), so the pass comes back
   * through that route to this decision's other routes, and as its record
   * lasts for the pass of the decision it goes back to (`passAnchor`), it
   * is not taken again on the way. With Play all routes off it counts as
   * a filler one does (docs/plan.md Phase 64 item 3): a reader's "Go on"
   * at a confirmation closes it, never offering "Choose again" as a route
   * left to play.
   */
  function nextAutoRoute(decision: ResolvedDecision): number {
    let back = -1;
    decision.routes.forEach((route, index) => {
      if (!settings.playAllRoutes) return;
      if (route.returnTo === undefined || route.filler === true) return;
      if (isPassPlayed(decision.index, index)) return;
      const span = route.endIndex - route.startIndex;
      const backRoute = decision.routes[back];
      if (back < 0 || span < backRoute.endIndex - backRoute.startIndex)
        back = index;
    });
    if (back >= 0) return back;
    const last = decision.continuingRoute;
    let best = -1;
    decision.routes.forEach((route, index) => {
      if (index === last || isPassPlayed(decision.index, index)) return;
      if (route.returnTo !== undefined) return;
      const span = route.endIndex - route.startIndex;
      const bestRoute = decision.routes[best];
      if (best < 0 || span < bestRoute.endIndex - bestRoute.startIndex)
        best = index;
    });
    if (best >= 0) return best;
    if (
      last >= 0 &&
      !isPassPlayed(decision.index, last) &&
      decision.routes[last].returnTo === undefined
    )
      return last;
    return -1;
  }

  /**
   * What a following decision takes (docs/content-format.md, "Branches"),
   * resolved from the outside in: the reader's last pick at the decision it
   * follows, and where `when` paths refine that route, the last pick at the
   * nested decision they name, and so on. The route taking the outcome, -1
   * where no route takes it (the decision passes on to `continueAt`), or
   * undefined when it follows none or no pick is known at a level needed.
   * The one resolver: the forward settle, the wheel's walk, `u` and the end
   * card all read it.
   */
  function followedRoute(decision: ResolvedDecision): number | undefined {
    if (decision.follows < 0) return undefined;
    let at = decision.follows;
    let takes: readonly Take[] = decision.takes;
    for (let depth = 0; depth <= decisions.length; depth += 1) {
      const picked = lastPick.get(at);
      if (picked === undefined) return undefined;
      const take = takes[picked];
      if (take === undefined) return -1;
      if (typeof take === "number") return take;
      at = take.decision;
      takes = take.takes;
    }
    return undefined;
  }

  /**
   * Where a following decision's firing goes: its matching route's first
   * item, or `continueAt` where it passes; -1 where it shows its choice
   * screen (no pick known, or no `follows`). Skip's reveal check and `u`'s
   * continuation read it.
   */
  function followTarget(decision: ResolvedDecision): number {
    const taken = followedRoute(decision);
    if (taken === undefined) return -1;
    return taken >= 0 ? decision.routes[taken].startIndex : decision.continueAt;
  }

  /**
   * Whether the walk passes a following decision straight on to its
   * `continueAt` (docs/content-format.md, "Branches"): it has no pick of
   * its own, and no route takes the pick at the decision it follows.
   */
  function passesFollowing(decision: ResolvedDecision): boolean {
    return !lastPick.has(decision.index) && followedRoute(decision) === -1;
  }

  /**
   * Marks the route played and last picked, pushes its frame, and enters its
   * first item: a `read` arrival from the choice screen, a `jump` from the
   * branch map, the flow's own from a following decision (`fireDecision`).
   * A `read` entry is reading on, an `advance` (docs/plan.md Phase 60 item
   * 9d): the route's first visual plays again below the seen edge. A jump
   * or skip's step is `nav`.
   */
  function enterRoute(
    decision: ResolvedDecision,
    routeIdx: number,
    arrives: ArrivalKind,
    picks: readonly PickChange[] = [],
  ): void {
    // The route the wheel went back out of, picked again at its screen.
    const again =
      passBase !== null &&
      !working &&
      whole() &&
      lastPick.get(decision.index) === routeIdx
        ? { decision: decision.index, route: routeIdx }
        : null;
    if (again !== null && passBase !== null)
      restorePass(routeSets(passBefore(passBase, decision.afterIndex, again)));
    // One passed again as part of a whole route is no fresh reading.
    if (!working) followFrom(decision, routeIdx, again);
    for (const { decision: at, route } of picks) {
      if (lastPick.get(at) === route) continue;
      setLastPick(at, route);
      if (whole() && followedNow(at) !== null) beginRoute(at, route);
    }
    if (!working || reads.turnOf(decision.routes[routeIdx].startIndex) < 0)
      forgetPassInside(decision.routes[routeIdx]);
    markPlayed(decision.index, routeIdx);
    setLastPick(decision.index, routeIdx);
    stack.push({ decision: decision.index, route: routeIdx });
    enterStray(decision.index, routeIdx);
    showItem(
      decision.routes[routeIdx].startIndex,
      arrives === "read" ? "advance" : "nav",
      arrives,
    );
  }

  /**
   * The decision hanging off the item at `index`, considering only the ones
   * inside the current route span: with no open frame a top-level decision,
   * otherwise a child of the open decision whose own route contains the
   * item. The forward settle asks it (`fireDecision`), as does skip's
   * reveal check.
   */
  function relevantDecision(index: number): number {
    const candidates = byAfter.get(index);
    if (candidates === undefined) return -1;
    const frame = stack[stack.length - 1];
    for (const candidate of candidates) {
      const decision = decisions[candidate];
      if (frame === undefined) {
        if (decision.parent < 0) return decision.index;
        continue;
      }
      // Inside an open route, two decisions are candidates: one the route
      // contains (or the span it led into, `holdsDecision`), and the
      // decision the reader is inside re-asked at its own `after` item —
      // backing into `after` and pressing forward again re-fires the
      // overlay (docs/content-format.md, "Branches").
      if (holdsDecision(frame, decision) || decision.index === frame.decision)
        return decision.index;
    }
    return -1;
  }

  /**
   * Drops the open frames of a decision being answered now, and every frame
   * inside them: re-opening a decision (its `after` settled again) abandons
   * the route context the reader navigated out of, so answering it cannot
   * leave a stale frame to pop later.
   */
  function closeFramesFor(decisionIndex: number): void {
    for (let depth = stack.length - 1; depth >= 0; depth -= 1) {
      if (stack[depth].decision === decisionIndex) {
        stack.length = depth;
        return;
      }
    }
  }

  /**
   * Whether an open view of this decision offers "Return to main route"
   * (docs/plan.md Phase 18, Branches): only once the decision's CONTINUING
   * route has been COMPLETED at least once — played through to its route end,
   * not merely entered. A continuation the reader has not reached the end of
   * is not a place to "return" to: from a re-offer they should pick the
   * continuing route to advance, and finishing it once opens the row on
   * every later re-opening and walked-to choice screen. A decision with no
   * continuing route is never offered one (unchanged).
   */
  function offersContinue(decision: ResolvedDecision): boolean {
    if (decision.continuingRoute < 0) return false;
    return (
      completed.get(decision.index)?.has(decision.continuingRoute) === true
    );
  }

  /**
   * Shows the overlay for a decision and pauses: the item under the cursor
   * is complete (`settled`), nothing is pending but the reader's pick, and
   * skip mode ends — an overlay is not something to skip past. `via` is the
   * route that just ended (a re-offer; past the routes, a shared span), or
   * -1 on a first fire, and `back` the route whose label the re-offer
   * names (through a span, the route that led into it); with `auto`
   * (play-all) the machine answers the choice itself. `over` is the item
   * under a re-offer from an enclosing decision's span (`spanReturn`).
   */
  function openChoice(
    decisionIndex: number,
    via: number,
    auto: boolean,
    back: Frame | null = via >= 0
      ? { decision: decisionIndex, route: via }
      : null,
    over?: number,
  ): void {
    const resumeSkip = skipping;
    closeFramesFor(decisionIndex);
    if (working) {
      landing = {
        kind: "choice",
        decision: decisionIndex,
        via,
        auto,
        back,
        over,
      };
      return;
    }
    jumpShown = null;
    const decision = decisions[decisionIndex];
    // A re-offer reached from a nested end past the end `via` names stands
    // over that nested end, as the walk's screen there does (`forwardOf`).
    const under =
      over ??
      (via >= 0 && viaEnd(decision, via) !== cursor ? cursor : undefined);
    pendingChoice = {
      decision: decisionIndex,
      continueOption: offersContinue(decision),
      via,
      ...(under === undefined ? {} : { over: under }),
    };
    drawUnder(drawnOf(currentScreen()));
    passBase = null; // reading opened it: no walk any more
    // Play all routes (docs/plan.md Phase 18) answers the choice itself, on
    // screen: a countdown, then the picked row, then the route.
    cancelAutoPick();
    if (auto) startAutoPick(decisionIndex, back, resumeSkip);
    // A skip burst pauses at a decision (docs/plan.md Phase 16): the overlay
    // ends the burst, and the pick never restarts it by itself — Tab on the
    // choice arms it for after the pick (Phase 43). Play-all's auto-pick
    // carries the burst on instead: the mode stays on, armed for the route
    // it enters. An answer that opened this choice keeps its arm for it.
    if (auto && resumeSkip) skipArmed = true;
    skipping = false;
    settled = true;
    cancelTimer();
    emit();
  }

  /**
   * Draws the choice opening now over item `index` (`drawnOf`): where that
   * is not the item on show, as at a `"return"` route's or span's end, the screen
   * moves there as a walked-to choice screen arrives (`showScreen`): a
   * `walk` arrival, a still, its own item's timing reset. Shown, so seen
   * (it is already, unless a jump led into the route).
   */
  function drawUnder(index: number): void {
    if (index === cursor) return;
    cursor = index;
    transition = "nav";
    arrive("walk");
    chainHeadAt = chainHeadMarkFor(cursor, false);
    markShown(cursor);
    holdElapsed = false;
    endedCount = 0;
    segment = null;
  }

  /**
   * Leaves the open choice for an answer: the cursor goes back to the item
   * the screen stands on in the walk (`anchorOf`), which may not be the one
   * drawn (`drawnOf`), so the step out of it reads as from that end
   * (`noteCameFrom`, a text chain's floor) whatever is drawn.
   */
  function leaveChoice(): void {
    if (pendingChoice === null) return;
    cursor = anchorOf(currentScreen());
    pendingChoice = null;
  }

  /**
   * The forward settle of a decision's `after` item. Returns true when a
   * decision did fire, so the caller does not move the cursor: the choice
   * pauses (ending any skip burst — docs/plan.md Phase 16), every time the
   * reader comes to it with `playAllRoutes` off, and with
   * `playAllRoutes` counting down to its next route in play order, or —
   * every route played — play-all resolves it at once. A following
   * decision with the pick it follows known shows no choice
   * (`takeFollowed`).
   */
  function fireDecision(flow: Flow): boolean {
    const index = relevantDecision(cursor);
    if (index < 0) return false;
    const decision = decisions[index];
    const taken = pickInForce(decision);
    if (taken !== undefined) {
      takeFollowed(decision, taken, flow);
      return true;
    }
    // The reader answers every choice they come to, one whose every route
    // has played this pass too: in a shared span come to by another route.
    if (!settings.playAllRoutes) openChoice(decision.index, -1, false);
    else if (nextAutoRoute(decision) >= 0) openChoice(decision.index, -1, true);
    else autoResolve(decision, flow);
    return true;
  }

  /**
   * A decision firing whose answer is known (`pickInForce`), a following
   * one in the main (docs/content-format.md, "Branches"): route `taken` is
   * entered at once, as a pick (played, last picked, its frame open), or,
   * -1, the decision passes on to `continueAt`. No choice shows, so a skip
   * burst carries on. Whole routes come here again with another pick, so
   * one passed forgets the route an earlier pick took.
   */
  function takeFollowed(
    decision: ResolvedDecision,
    taken: number,
    flow: Flow,
  ): void {
    closeFramesFor(decision.index);
    const aside = topDetour();
    if (aside?.decision === decision.index && aside.entered !== true)
      following = {
        ...following,
        detours: [
          ...following.detours.slice(0, -1),
          { ...aside, entered: true },
        ],
      };
    if (taken >= 0) {
      enterRoute(decision, taken, flow);
      return;
    }
    if (whole()) setLastPick(decision.index, -1);
    join(decision, flow);
  }

  /**
   * Play-all at a decision whose every route has played (with one left, the
   * choice shows its auto-pick instead): `continueAt`, else — for a
   * pure-choice decision — the all-played close below.
   */
  function autoResolve(decision: ResolvedDecision, flow: Flow): void {
    closeFramesFor(decision.index);
    if (decision.continueAt >= 0) {
      join(decision, flow);
      return;
    }
    closeIfPureAndComplete(decision, flow);
  }

  /**
   * The all-played rule for a pure-choice decision (docs/plan.md Phase 13):
   * once every route of a decision WITHOUT `continuingRoute` has played, the
   * decision CLOSES — at the end of one of them, or under play-all when come
   * to again (`fireDecision`) — and author flow continues after the
   * whole menu region: max route end + 1, the Ren'Py fall-through, never
   * inside another route's span (the routes tile the region, so a re-arrival
   * at `after` with all played resumes past every route, not at `after` + 1).
   * Beyond the last item the story ends, on the item under the cursor
   * (`overAt` where that is no route's end). A nested region that
   * runs to the end of its enclosing route ends that route instead: the
   * enclosing decision's route-end handling runs (re-offer, join or close),
   * never a fall-through into the parent's next route. Returns true when the
   * decision closed, so the caller neither pauses nor re-offers. At the end
   * of a route (`ended`) of a decision followed whole it closes whatever is
   * left to play (`isWhole`).
   */
  function closeIfPureAndComplete(
    decision: ResolvedDecision,
    flow: Flow,
    ended = false,
  ): boolean {
    if (decision.continuingRoute >= 0) return false;
    if (nextAutoRoute(decision) >= 0 && !(ended && isWhole(decision)))
      return false;
    closeFramesFor(decision.index);
    const next = regionEnd(decision) + 1;
    const frame = stack[stack.length - 1];
    if (
      frame !== undefined &&
      holdsDecision(frame, decision) &&
      next > frameEnd(frame)
    ) {
      handleRouteEnd(flow);
      return true;
    }
    if (next >= count) {
      if (working) {
        landing = { kind: "end" };
        return true;
      }
      settled = true;
      skipping = false;
      // Passed on the way through a scene, the choice the reader stands at
      // is no route's end: its routes come next in the array, not the story.
      if (!routeEnds.has(cursor)) {
        overAt = arrival.number;
        openStack(framesAround(cursor));
      }
      emit();
      return true;
    }
    showItem(next, flowTransition(flow), flow);
    return true;
  }

  /**
   * Proceeds to a decision's `continueAt`, its own frames already closed.
   * A join past the end of the enclosing open route (nested routes sharing
   * an ending: the inner continuing or `continue` route ends on the
   * enclosing route's last item) leaves that route too, so its route-end
   * handling runs — it completes, and joins, re-offers or closes in turn —
   * rather than leaving a stale frame open (docs/plan.md Phase 13, Nested
   * branches).
   */
  function join(decision: ResolvedDecision, flow: Flow): void {
    const frame = stack[stack.length - 1];
    if (
      frame !== undefined &&
      holdsDecision(frame, decision) &&
      decision.continueAt > frameEnd(frame)
    ) {
      handleRouteEnd(flow);
      return;
    }
    showItem(decision.continueAt, flowTransition(flow), flow);
  }

  /**
   * True when the cursor is on the last item of the innermost open route,
   * or of the shared span that route led into (`frameEnd`).
   */
  function atRouteEnd(): boolean {
    const frame = stack[stack.length - 1];
    if (frame === undefined) return false;
    return cursor === frameEnd(frame);
  }

  /** The shared span `ref` names. */
  function spanOf(ref: SpanRef): ResolvedSpan {
    return decisions[ref.decision].shared[ref.span];
  }

  /**
   * The spans read one after another from span `ref`: it, the span its
   * `then` names, and so on (`resolveThens` leaves no loop).
   */
  function chainOf(ref: SpanRef): SpanRef[] {
    const chain = [ref];
    for (let next = spanOf(ref).then; next !== undefined; ) {
      if (chain.length > spanCount) break;
      chain.push(next);
      next = spanOf(next).then;
    }
    return chain;
  }

  /**
   * The span of a frame's route's chain (`chainOf` its `then`) the cursor
   * is in, or null (docs/content-format.md, "Branches"): through the spans
   * the open frame stays the route the reader picked, and a span lies
   * outside every route reading it, so the cursor inside it says the
   * route's end is behind. The spans of a chain are disjoint.
   */
  function currentSpan(frame: Frame): SpanRef | null {
    const then = decisions[frame.decision].routes[frame.route].then;
    if (then === undefined) return null;
    for (const ref of chainOf(then)) {
      const span = spanOf(ref);
      if (cursor >= span.startIndex && cursor <= span.endIndex) return ref;
    }
    return null;
  }

  /**
   * Whether `route` of `decision` goes on into a between-only span of its
   * own decision (`ResolvedSpan.between`; since 1.18.0). A route of
   * another decision naming one reads it as any span.
   */
  function betweenOf(
    decision: ResolvedDecision,
    route: ResolvedRoute,
  ): boolean {
    const then = route.then;
    return (
      then !== undefined &&
      then.decision === decision.index &&
      spanOf(then).between
    );
  }

  /**
   * Whether the end of `frame`'s route, the cursor not yet in its span,
   * skips the between-only span its `then` names (docs/content-format.md,
   * "Branches", `between`; folder_model.py `between_span`): every route of
   * the decision has played this pass (`nextAutoRoute`, the all-played
   * test), so the route's own end acts, a pure choice closing past its
   * region. Otherwise the span plays and its end offers the choice again.
   */
  function skipsBetween(frame: Frame): boolean {
    const decision = decisions[frame.decision];
    return (
      betweenOf(decision, decision.routes[frame.route]) &&
      currentSpan(frame) === null &&
      nextAutoRoute(decision) < 0
    );
  }

  /** The last item of a frame's route, or of its span when the cursor is in it. */
  function frameEnd(frame: Frame): number {
    const here = currentSpan(frame);
    return here !== null
      ? spanOf(here).endIndex
      : decisions[frame.decision].routes[frame.route].endIndex;
  }

  /**
   * Whether the open frame `frame` holds `decision` (docs/content-format.md,
   * "Branches"): the cursor is in the span the decision lies in, entered
   * from the frame's route, or the frame's route holds the decision.
   */
  function holdsDecision(frame: Frame, decision: ResolvedDecision): boolean {
    const here = currentSpan(frame);
    if (here !== null)
      return (
        decision.holderSpan >= 0 &&
        decision.parent === here.decision &&
        decision.holderSpan === here.span
      );
    const route = decisions[frame.decision].routes[frame.route];
    return (
      decision.holderSpan < 0 &&
      decision.parent === frame.decision &&
      decision.afterIndex >= route.startIndex &&
      decision.afterIndex <= route.endIndex
    );
  }

  function holderEnd(decision: ResolvedDecision): number {
    return holderEndOf(decisions, decision);
  }

  /** Whether `outer` is `inner` or encloses it (the `parent` chain). */
  function encloses(outer: number, inner: number): boolean {
    for (
      let at = inner, depth = 0;
      at >= 0 && depth <= decisions.length;
      at = decisions[at].parent, depth += 1
    )
      if (at === outer) return true;
    return false;
  }

  /**
   * Drops the open frames of decision `outer` and of every decision it
   * encloses, through routes and spans: the frames a span of `outer`
   * leaves on the way in (`enterSpan`).
   */
  function closeInside(outer: number): void {
    const at = stack.findIndex((frame) => encloses(outer, frame.decision));
    if (at >= 0) stack.length = at;
  }

  /**
   * The item the forward step off a frame's end shows next (`frameEnd`),
   * or -1 where it opens a choice or closes a decision instead: a route
   * with `then` its span's first item; a span with `then` the next span's
   * first item; any other span its decision's `continueAt` when it joins
   * there (`spanJoins`); any other route `continueAt` when it joins
   * (`endJoins`). Skip's reveal check and `u`'s continuation read it.
   */
  function endStep(frame: Frame): number {
    const decision = decisions[frame.decision];
    const then = decision.routes[frame.route].then;
    if (then !== undefined && !skipsBetween(frame)) {
      const here = currentSpan(frame);
      if (here === null) return spanOf(then).startIndex;
      const next = spanOf(here).then;
      if (next !== undefined) return spanOf(next).startIndex;
      if (spanReturn(frame, here) !== null) return -1;
      const owner = decisions[here.decision];
      return spanJoins(owner, here, frame) ? owner.continueAt : -1;
    }
    return endJoins(decision, frame.route) ? decision.continueAt : -1;
  }

  /**
   * The route frames enclosing item `index`, outermost first (copies):
   * each route holding it, and for each shared span holding it the route
   * that led in (`leadInto`), which the span lies outside; the frames
   * around a span are those around its decision, whose own frame a span
   * closes.
   */
  function framesAround(index: number, positional = false): Frame[] {
    const found: Frame[] = [];
    let at = index;
    for (let depth = 0; depth <= 2 * decisions.length; depth += 1) {
      const holder = holderAt[at] ?? null;
      if (holder === null) break;
      const strayed = !positional && strays.has(strayKey(holder));
      if ("frame" in holder) {
        if (!strayed) found.unshift({ ...holder.frame });
        at = decisions[holder.frame.decision].afterIndex;
      } else {
        const led = strayed ? null : leadInto(holder.ref);
        if (led !== null) found.unshift({ ...led });
        at = decisions[holder.ref.decision].afterIndex;
      }
    }
    return found;
  }

  /** The key of a route or span in `strays`. */
  function strayKey(holder: Holder): string {
    return "frame" in holder
      ? `r${String(holder.frame.decision)}:${String(holder.frame.route)}`
      : `s${spanKey(holder.ref)}`;
  }

  /**
   * The narrowest route or span holding item `index` that the reader did
   * not stray into (`strays`), or null on the main line: what the walk
   * steps off the end of, and the level of a decision there.
   */
  function holderIn(index: number): Holder | null {
    let holder = holderAt[index] ?? null;
    for (
      let depth = 0;
      holder !== null && strays.size > 0 && depth <= 2 * decisions.length;
      depth += 1
    ) {
      if (!strays.has(strayKey(holder))) break;
      const decision =
        "frame" in holder ? holder.frame.decision : holder.ref.decision;
      holder = holderAt[decisions[decision].afterIndex] ?? null;
    }
    return holder;
  }

  /**
   * Records which routes and spans around item `index`, just shown by
   * reading or a restore, the open frames leave out (`strays`): a route
   * with no frame, a span whose lead (`leadInto`) has none. The others
   * are entered.
   */
  function noteStrays(index: number): void {
    let changed = false;
    let at = index;
    for (let depth = 0; depth <= 2 * decisions.length; depth += 1) {
      const holder = holderAt[at] ?? null;
      if (holder === null) break;
      let frame: Frame | null;
      if ("frame" in holder) {
        frame = holder.frame;
        at = decisions[holder.frame.decision].afterIndex;
      } else {
        frame = leadInto(holder.ref);
        at = decisions[holder.ref.decision].afterIndex;
      }
      const open =
        frame !== null &&
        stack.some(
          (f) => f.decision === frame.decision && f.route === frame.route,
        );
      const key = strayKey(holder);
      if (open === strays.has(key)) {
        changed = true;
        if (open) strays.delete(key);
        else strays.add(key);
      }
    }
    if (changed) {
      sound?.invalidate();
      pictures?.invalidate();
    }
  }

  /** Marks route `routeIdx` of decision `decision` entered (`strays`). */
  function enterStray(decision: number, routeIdx: number): void {
    if (strays.delete(strayKey({ frame: { decision, route: routeIdx } }))) {
      sound?.invalidate();
      pictures?.invalidate();
    }
  }

  /**
   * Runs `build` as if the reader had strayed nowhere: the walk's static
   * tables (`joinsTo`, `passesInto`) hold the story's steps.
   */
  function positionally<K, V>(build: () => Map<K, V[]>): Map<K, V[]> {
    const saved = strays;
    strays = new Set();
    try {
      // A span's end may join for one lead and not another
      // (`lastRouteSpan`), and a route's end may go into a between-only
      // span or past it (`walkSkipsBetween`): the table holds the steps of
      // each.
      const modes: ("play" | "skip")[] = hasBetween ? ["play", "skip"] : [];
      betweenMode = modes[0] ?? "dynamic";
      spanLeadMode = "inside";
      const map = build();
      const more = (): void => {
        for (const [key, list] of build())
          map.set(key, [...(map.get(key) ?? []), ...list]);
      };
      for (const mode of modes.slice(1)) {
        betweenMode = mode;
        more();
      }
      if (!settings.playAllRoutes) return map;
      spanLeadMode = "outside";
      for (const mode of modes.length > 0 ? modes : ["dynamic" as const]) {
        betweenMode = mode;
        more();
      }
      return map;
    } finally {
      strays = saved;
      spanLeadMode = "dynamic";
      betweenMode = "dynamic";
    }
  }

  /**
   * Enters item `index` as if each route enclosing it had been picked
   * (`jumpToUnseen`, `MachineOptions.startAt`): skip ends, armed skip too
   * (a jump, not an answer), any open choice is left, and the open frames
   * become the item's own, each route marked played and made its
   * decision's last pick, so a forward press carries on inside the route
   * and the route rows' seen marks agree. The caller shows the item. A
   * span it lands in keeps the route that led in before the jump, and a
   * route it lands in leads into its spans from now on (`noteLeads`). The
   * played-this-pass record keeps only the decisions before the item (as a
   * bookmark taken there would hold it; the walk's starting record when
   * the wheel had rewound it), so reading on plays the later decisions'
   * routes afresh: every landing (`u`, the map's span and chapter jumps,
   * the URL start) treats the record alike (docs/plan.md Phase 63 item 8c).
   */
  function enterRoutesAround(index: number, mapped: boolean): void {
    leaveReading();
    if (whole()) endDetours();
    restorePass(
      routeSets(passBefore(passBase ?? passNow(), index, null, mapped)),
    );
    passBase = null;
    const kept = whole() ? landedRecord(index) : null;
    noteLeads(); // before the choice goes: one over a span's end notes none
    cancelAutoPick();
    skipping = false;
    skipArmed = false;
    pendingChoice = null;
    stack.length = 0;
    for (const frame of framesAround(index, true)) {
      markPlayed(frame.decision, frame.route);
      setLastPick(frame.decision, frame.route);
      stack.push(frame);
    }
    if (kept !== null) landIn(kept);
    if (mapped) offerHalfway(index);
    noteStrays(index); // each route around it entered
    noteLeads();
    noteBetweenAt(index);
  }

  /**
   * Whether flow has gone past a decision's menu region: a route that joins
   * at its `continueAt` completed (the continuing route, or a `continue`
   * one), or — a pure choice — every route played (the all-played close).
   * A following decision that passes on for the reader's pick (no route
   * takes it) has been passed once its `continueAt` is read. A route with
   * `then` passes the decision of its span when that span is a
   * `"continue"` one (`passers`), not by its own `result`, which is moot.
   */
  function decisionPassed(decision: ResolvedDecision): boolean {
    if (decision.continuingRoute >= 0) {
      const done = completed.get(decision.index);
      return (
        decision.routes.some(
          (route, routeIdx) =>
            route.then === undefined &&
            joinsAtContinue(route) &&
            done?.has(routeIdx) === true,
        ) ||
        passers[decision.index].some(
          (lead) => completed.get(lead.decision)?.has(lead.route) === true,
        ) ||
        // A following decision no route of which takes the reader's pick
        // passes on to `continueAt`: read there, flow has passed it.
        (followedRoute(decision) === -1 && visited.has(decision.continueAt))
      );
    }
    // `u` reads the cumulative record (seen routes), not this pass's; a
    // filler route going back to an enclosing decision is never needed.
    return decision.routes.every(
      (route, routeIdx) =>
        route.filler === true || isPlayed(decision.index, routeIdx),
    );
  }

  /**
   * Whether item `index` lies behind an unpassed decision: after its menu
   * region, within the route that holds the decision (anywhere after, for a
   * top-level one).
   */
  function behindDecision(index: number): boolean {
    for (const decision of decisions) {
      if (index <= regionEnds[decision.index]) continue;
      if (decisionPassed(decision)) continue;
      if (decision.parent < 0) return true;
      if (index <= holderEnd(decision)) return true;
    }
    return false;
  }

  /**
   * What the reader's next forward step reads, which `u` leaves to Space
   * (`jumpToUnseen`): the unseen run a plain step would show — from the
   * next item, or a route end's join (`endJoins`) — up to a route boundary,
   * and the decision the step would open when none of its routes has been
   * played yet (its routes are the reader's pick). A re-offered decision is
   * not excluded: its unplayed routes are what the end card points `u` at.
   */
  function continuation(): { run: Set<number>; decision: number } {
    const run = new Set<number>();
    let decision = -1;
    let start = -1;
    if (pendingChoice !== null) {
      decision = pendingChoice.decision;
    } else if (whole()) {
      const next = peek();
      if (next.kind === "choice") decision = next.decision;
      if (next.kind === "item") start = next.ahead;
    } else if (relevantDecision(cursor) >= 0) {
      decision = relevantDecision(cursor);
      // A following decision showing no choice steps on by itself.
      const target = followTarget(decisions[decision]);
      if (target >= 0) {
        start = target;
        decision = -1;
      }
    } else if (atRouteEnd()) {
      start = endStep(stack[stack.length - 1]);
    } else if (!nothingFollows()) {
      start = cursor + 1;
    }
    if (decision >= 0 && (played.get(decision)?.size ?? 0) > 0) decision = -1;
    for (let index = start; index >= 0 && index < count; index += 1) {
      if (visited.has(index)) break;
      run.add(index);
      if (routeEnds.has(index) || routeStarts.has(index + 1)) break;
    }
    return { run, decision };
  }

  /**
   * Which decisions the reader reached, by index (a map click may open one,
   * `u` may land in its routes): its `after` item seen, a route of it
   * entered, or a decision nested in it reached. Whatever led inside
   * counts: a chapter jump with Spoilers on lands in routes whose `after`
   * is unread (`enterAt`). render/mapmodel.ts `markMap` draws the same
   * rule. Linear in decisions: `innerFirst` carries each one up before its
   * parent is read.
   */
  function reachedDecisions(): boolean[] {
    const reached = decisions.map(
      (decision) =>
        visited.has(decision.afterIndex) ||
        (played.get(decision.index)?.size ?? 0) > 0 ||
        (completed.get(decision.index)?.size ?? 0) > 0,
    );
    for (const decision of innerFirst) {
      if (reached[decision.index] && decision.parent >= 0)
        reached[decision.parent] = true;
    }
    return reached;
  }

  /** What `u` leaves alone: Space's continuation, and decisions reached. */
  interface UnseenScope {
    readonly run: Set<number>;
    readonly decision: number;
    readonly reached: readonly boolean[];
  }

  /** The scope `u` judges unseen items by, as of now (`reachableUnseen`). */
  function unseenScope(): UnseenScope {
    return { ...continuation(), reached: reachedDecisions() };
  }

  /**
   * Whether `u` may land on unseen item `index` (`jumpToUnseen` rules): not
   * Space's continuation, inside no route of a decision not reached
   * (`reachedDecisions`) and behind no unpassed decision.
   */
  function reachableUnseen(index: number, scope: UnseenScope): boolean {
    if (visited.has(index) || scope.run.has(index)) return false;
    // A filler route going back to an enclosing decision is never unseen
    // content to find (Play all routes never picks it).
    if (fillerItem[index]) return false;
    for (const frame of framesAround(index)) {
      if (frame.decision === scope.decision) return false;
      if (scope.reached[frame.decision] !== true) return false;
    }
    return !behindDecision(index);
  }

  /** `u`'s landing: the next reachable unseen item, wrapping; -1 if none. */
  function unseenTarget(): number {
    if (visited.size >= count) return -1;
    const scope = unseenScope();
    for (let step = 1; step < count; step += 1) {
      const index = (cursor + step) % count;
      if (reachableUnseen(index, scope)) return index;
    }
    return -1;
  }

  /** An unplayed route of a decision the reader answered otherwise. */
  function declined(frame: Frame): boolean {
    return (
      !isPlayed(frame.decision, frame.route) &&
      (played.get(frame.decision)?.size ?? 0) > 0
    );
  }

  /**
   * Whether play-all has a route left to play this pass at a decision
   * around the item under the cursor, or on the way back out of the shared
   * span it ends (`spanReturn`), so the story goes on from its end.
   */
  function playsOn(): boolean {
    const top = stack[stack.length - 1];
    const span = top === undefined ? null : currentSpan(top);
    if (span !== null && spanReturn(top, span) !== null) return true;
    const around = new Set(stack.map((frame) => frame.decision));
    const at = holderIn(cursor);
    let index = -1;
    if (at !== null) index = "ref" in at ? at.ref.decision : at.frame.decision;
    for (; index >= 0 && !around.has(index); index = decisions[index].parent)
      around.add(index);
    return [...around].some((index) => nextAutoRoute(decisions[index]) >= 0);
  }

  /**
   * Whether item `index` is an ENDING item, where the end card can show
   * (docs/plan.md Phase 18): the last item of the array on the main line,
   * or the final item of a route or shared span the story ends with
   * (`endOutcome`).
   */
  function isEnding(index: number): boolean {
    const outcome = endOutcome(
      decisions,
      index,
      holderIn(index),
      ({ afterIndex }) => holderIn(afterIndex),
    );
    return outcome === null ? index === count - 1 : outcome === "ends";
  }

  /** The end card's counts (`EndCard`). */
  function endCardView(): EndCard {
    let unseenRoutes = 0;
    for (const decision of decisions) {
      decision.routes.forEach((route, routeIdx) => {
        if (isPlayed(decision.index, routeIdx)) return;
        if (route.filler === true) return; // never needed
        for (let i = route.startIndex; i <= route.endIndex; i += 1) {
          if (!visited.has(i)) {
            unseenRoutes += 1;
            return;
          }
        }
      });
    }
    let otherUnseen = false;
    for (let i = 0; i < count && !otherUnseen; i += 1) {
      if (visited.has(i) || fillerItem[i]) continue;
      otherUnseen = framesAround(i).every((frame) =>
        isPlayed(frame.decision, frame.route),
      );
    }
    return Object.freeze({
      unseenRoutes,
      otherUnseen,
      nextUnseen: unseenTarget() >= 0,
    });
  }

  /**
   * A forward advance off a route's last item (docs/content-format.md,
   * "Branches"): the route is COMPLETED — recorded in the `completed` set —
   * then pop the frame, and by the route's kind — the continuing route
   * proceeds to `continueAt` (its own completion is recorded right here, at
   * the join), and so does a `continue` route unless play-all still has a
   * route of the decision to play this pass (`endJoins`); any other route
   * re-opens the decision, and that re-offer includes "return to main
   * route" only if the decision's CONTINUING route has already completed
   * (docs/plan.md Phase 18) — the route that just finished opens the row
   * only by being that route, a `continue` route completing only itself. A
   * pure-choice decision whose every route has now played does not re-open:
   * it closes and flow continues past the whole menu region (docs/plan.md
   * Phase 13), ending the story when the region runs to the last item. A
   * route going on into a between-only span its decision has no route
   * unplayed for this pass ends here as one without `then`
   * (`skipsBetween`).
   */
  function handleRouteEnd(flow: Flow): void {
    const frame = stack[stack.length - 1];
    const decision = decisions[frame.decision];
    const then = decision.routes[frame.route].then;
    if (then !== undefined && !skipsBetween(frame)) {
      const here = currentSpan(frame);
      if (here !== null) endSpan(frame, here, flow);
      else enterSpan(frame, then, flow);
      return;
    }
    // Skipped from here: the reader is in the span from no route now, and
    // the walk goes past it from every route's end, as reading on does.
    if (then !== undefined) noteBetweenIn(then, null);
    addTo(completedOf(decision.index), frame.route);
    const back = decision.routes[frame.route].returnTo;
    if (back !== undefined) {
      if (isWhole(decision) && working)
        landing = { kind: "stop", frame, via: frame.route, returnTo: back };
      else returnToChoice(back, frame);
      return;
    }
    if (closeIfPureAndComplete(decision, flow, true)) return;
    stack.pop();
    if (endJoins(decision, frame.route)) {
      join(decision, flow);
      return;
    }
    if (isWhole(decision) && working) {
      landing = { kind: "stop", frame, via: frame.route };
      return;
    }
    // The same pause as `fireDecision`: a skip burst stops at this re-offer
    // too (docs/plan.md Phase 16); only `playAllRoutes` answers it itself.
    if (settings.playAllRoutes) {
      if (
        afreshAtEnding(decision, afterRouteEnd(decision.index, frame.route))
      ) {
        if (stopsAside(decision)) {
          landing = { kind: "stop", frame, via: frame.route };
          return;
        }
        startAfresh(decision);
      }
      if (nextAutoRoute(decision) >= 0)
        openChoice(decision.index, frame.route, true);
      else autoResolve(decision, flow);
      return;
    }
    openChoice(decision.index, frame.route, false);
  }

  /**
   * The pass as it was before `decision`, none of its routes played in it.
   * It comes to the choices past there again, so none is offered later.
   */
  function startAfresh(decision: ResolvedDecision): void {
    const { afterIndex, index } = decision;
    restorePass(passAt(afterIndex));
    for (let route = 0; route < decision.routes.length; route += 1)
      if (passAnchor(index, route) >= afterIndex) unplayThisPass(index, route);
    const exits = following.exits.filter(
      ({ offer }) =>
        offer === undefined || decisions[offer].afterIndex < afterIndex,
    );
    following = { ...following, exits };
  }

  /**
   * Whether, under Play all routes, the end of a route or span of
   * `decision` whose walk step is `step` starts the pass afresh at the
   * decision (docs/plan.md Phase 63 item 8b): every route has played this
   * pass, so play-all would join at `continueAt`, but the walk stops there
   * (`step` null: an ending route's or span's end at a decision with a
   * continuing route). Reading does not carry on past where the walk
   * stops: the choice is offered again over that end, and with the pass
   * starting afresh from the decision, as for a route going back with none
   * left (`returnToChoice`), the countdown takes the shortest route again.
   * Only the reader's own pick of a route played already, or a jump into
   * one, reaches such an end with nothing unplayed (play-all plays the
   * continuing route last).
   */
  function afreshAtEnding(
    decision: ResolvedDecision,
    step: Screen | null,
  ): boolean {
    return (
      step === null && decision.continueAt >= 0 && nextAutoRoute(decision) < 0
    );
  }

  /**
   * The end of a route going back to an enclosing decision (`returnTo`,
   * since 1.18.0; docs/content-format.md, "Branches"): the reader leaves
   * the route's decision and every route holding it up to decision
   * `outer` (left, not completed; `closeInside`), and `outer`'s choice
   * screen is offered again as at the end of one of its `"return"` routes,
   * drawn over its `after` item (`drawnOf`), the return row by its rule. With Play
   * all routes off it is always offered, a pure choice whose every route
   * has played this pass included: the reader asked to choose again, and
   * the route they left was not finished. Under Play all routes (the
   * reader's own pick, or play-all's of one with content) it counts down
   * to the next route unplayed this pass, the status line naming the
   * route that went back; with none left, the pass starts afresh from
   * `outer`, as on its choice screen walked to by the wheel (`passAt`:
   * `outer` and every decision after its `after` item unplayed this
   * pass), so the countdown takes the shortest route again. Its screen is
   * the walk's (`afterRouteEnd`): `via` `BACK_VIA`, standing at the item
   * the step left. Under Play all routes a route going back with content
   * (no `filler`, since 1.19.0; docs/plan.md Phase 64 item 3) leaves the
   * routes it came in by from `outer` unplayed this pass (`wayIn`), so
   * the countdown comes back through them to the nested decision's other
   * routes, and
   * stays played this pass itself while `outer`'s pass lasts
   * (`passAnchor`), a pass starting afresh here included.
   */
  function returnToChoice(outer: number, frame: Frame): void {
    const content =
      settings.playAllRoutes &&
      decisions[frame.decision].routes[frame.route].filler !== true;
    // One read by whole routes is not asked in the middle of its route
    // unless the reader picked the route going back to it, nor is one a
    // detour began after: the decision that went back offers its next route
    // itself. An answered test has nothing to ask.
    const { asked } = following;
    const own =
      !isAnswered(decisions[outer]) &&
      asked?.decision === frame.decision &&
      asked.route === frame.route;
    const detour = topDetour();
    if (
      working &&
      ((isWhole(decisions[outer]) && !own) ||
        (detour !== null &&
          reads.turnOf(decisions[outer].afterIndex) < detour.since))
    ) {
      landing = { kind: "stop", frame, via: frame.route };
      return;
    }
    // Of whole routes, one read to its end is not come back to.
    const inner = decisions[frame.decision];
    const ends =
      whole() &&
      nextAutoRoute(inner) < 0 &&
      reads.turnOf(regionEnd(inner) + 1) >= 0;
    if (content && !ends)
      for (const left of wayIn(frame.decision, outer))
        if (!isAnswered(decisions[left.decision]))
          unplayThisPass(left.decision, left.route);
    closeInside(outer);
    const decision = decisions[outer];
    if (settings.playAllRoutes && nextAutoRoute(decision) < 0) {
      startAfresh(decision);
      // Taken this pass all the same: the pass starting afresh must not
      // take it again (`passAnchor`).
      if (content) markPlayed(frame.decision, frame.route);
    }
    openChoice(outer, BACK_VIA, settings.playAllRoutes, frame, cursor);
  }

  /**
   * The routes a reading came through from decision `outer` into decision
   * `inner` nested in it, innermost first: for each decision on the way
   * out, the route holding it, or for one inside a shared span the route
   * that led into that span (`leadInto`, which may be a route of a
   * decision deeper than the span's own, as `ledFrom` walks), up to and
   * including `outer`'s route. A route going back with content leaves
   * them all unplayed this pass (`returnToChoice`): entering `outer`'s
   * route again does not play afresh a decision inside a span it goes on
   * into, so each is left itself.
   */
  function wayIn(inner: number, outer: number): Frame[] {
    const way: Frame[] = [];
    let at = inner;
    for (
      let depth = 0;
      at !== outer && at >= 0 && depth <= 2 * decisions.length;
      depth += 1
    ) {
      const holder = holderAt[decisions[at].afterIndex] ?? null;
      if (holder === null) break;
      const frame = "frame" in holder ? holder.frame : leadInto(holder.ref);
      if (frame === null || frame.decision === at) {
        at = decisions[at].parent;
        continue;
      }
      way.push({ ...frame });
      at = frame.decision;
    }
    return way;
  }

  /**
   * Takes route `routeIdx` of decision `decisionIndex` out of this pass's
   * record (not the cumulative one): the route a route going back with
   * content left (`returnToChoice`), which Play all routes comes back
   * through.
   */
  function unplayThisPass(decisionIndex: number, routeIdx: number): void {
    const set = passPlayed.get(decisionIndex);
    if (set === undefined || !set.has(routeIdx)) return;
    notePass(decisionIndex);
    set.delete(routeIdx);
    if (set.size === 0) passPlayed.delete(decisionIndex);
    passExport = null;
    if (hasBetween) {
      sound?.invalidate();
      pictures?.invalidate();
    }
  }

  /**
   * The end of a route with `then` (docs/content-format.md, "Branches"),
   * or of a span with `then` the route led into: flow enters the span in
   * place of acting on the route's or span's `result`. The route's frame
   * stays open, so the reader stays in it through the span (`currentSpan`);
   * the frames of the span's decision and of every decision inside it,
   * through routes and spans, are left (a span of an enclosing decision
   * leaves the routes holding this one there, not completed). Reading on
   * is an `advance`, skip's step `nav`. Under Play all routes a span
   * another route of this pass has reached already is skipped through, as
   * Tab would: the burst is the span's own (`spanSkip`), unless one was
   * running. A between-only span is read at each entry: it plays between
   * routes, once between each two.
   */
  function enterSpan(frame: Frame, then: SpanRef, flow: Flow): void {
    stack.pop();
    closeInside(then.decision);
    stack.push(frame);
    noteLead(then, frame);
    if (spanOf(then).between) noteBetweenIn(then, frame);
    if (
      !skipping &&
      settings.playAllRoutes &&
      !spanOf(then).between &&
      readThisPass(then, frame) &&
      (settings.skipReadGoingBack || !readBefore(spanOf(then).startIndex))
    ) {
      skipArmed = true; // `showItem` starts it, or not, on the span's first item
      spanSkipArm = true;
      spanSkipBy = frame;
    }
    showItem(spanOf(then).startIndex, flowTransition(flow), flow);
  }

  /**
   * Whether a route of this pass other than `frame`'s has reached span
   * `ref` already: one of its leads played this pass (`passPlayed`, which
   * the wheel rewinds), whose end goes nowhere else.
   */
  function readThisPass(ref: SpanRef, frame: Frame): boolean {
    return leads[ref.decision][ref.span].some(
      (lead) =>
        (lead.decision !== frame.decision || lead.route !== frame.route) &&
        isPassPlayed(lead.decision, lead.route),
    );
  }

  /**
   * The end of a shared span (docs/content-format.md, "Branches"): a span
   * with `then` goes on into the span it names (`enterSpan`), the route
   * that led in still open. Otherwise the route that led in completes
   * now, its frame closes, and the span's `result` acts at the span's
   * decision as a route of it ending that way would (`handleRouteEnd`): a
   * pure choice with every route played closes past its region;
   * `"continue"` joins at `continueAt` (under play all, once no route is
   * unplayed this pass); otherwise the choice is offered again, the
   * return row by its rule. A span's own burst ends here, with no flip
   * reported: its pill said it was read already, and the reader reads on
   * from the result. The decisions the span holds have closed by now:
   * each one's join, or close, lies inside the span or ends it here.
   */
  function endSpan(frame: Frame, then: SpanRef, flow: Flow): void {
    const onward = spanOf(then).then;
    if (onward !== undefined) {
      enterSpan(frame, onward, flow);
      return;
    }
    addTo(completedOf(frame.decision), frame.route);
    stack.pop();
    const decision = decisions[then.decision];
    let next = flow;
    if (
      skipping &&
      spanSkip &&
      spanSkipBy?.decision === frame.decision &&
      spanSkipBy.route === frame.route
    ) {
      skipping = false;
      skipReported = false; // quiet: the burst's end is the span's
      next = "read";
    }
    if (!skipping) spanSkip = false;
    const back = spanReturn(frame, then);
    if (back !== null) {
      // The routes holding the decision offered again are open again: from
      // the span's decision's (or the route led into a span of it) inwards,
      // each span's the route that led into it in this reading.
      const around = framesAround(back.decision.afterIndex);
      const from = around.findIndex((f) => encloses(then.decision, f.decision));
      for (const open of around.slice(Math.max(0, from))) stack.push(open);
      if (back.close) closeIfPureAndComplete(back.decision, next, true);
      else openChoice(back.decision.index, -1, true, frame, cursor);
      return;
    }
    // A span read between a choice's routes offers it again while one is
    // left, a choice followed whole included.
    const again = spanOf(then).between && nextAutoRoute(decision) >= 0;
    if (closeIfPureAndComplete(decision, next, !again)) return;
    if (spanJoins(decision, then, frame) && !(again && whole())) {
      join(decision, next);
      return;
    }
    const via = decision.routes.length + then.span;
    if (isWhole(decision) && !again && working) {
      landing = { kind: "stop", frame, via };
      return;
    }
    if (settings.playAllRoutes) {
      if (afreshAtEnding(decision, afterSpanEnd(then))) {
        if (stopsAside(decision)) {
          landing = { kind: "stop", frame, via };
          return;
        }
        startAfresh(decision);
      }
      if (nextAutoRoute(decision) >= 0)
        openChoice(decision.index, via, true, frame);
      else autoResolve(decision, next);
      return;
    }
    openChoice(decision.index, via, false, frame);
  }

  /**
   * Under Play all routes, where the end of shared span `then`, entered
   * from the route of `frame`, goes before the span's `result` acts at the
   * span's own decision (docs/content-format.md, "Branches"; docs/plan.md
   * Phase 60 item 9i2). From the route's decision outwards, short of the
   * span's, through the way each decision was reached (`ledFrom`: for one
   * inside a span, the route that led into that span): the first decision
   * with a route unplayed this pass is offered again (`close` false); a
   * pure choice every route of which has played, whose fall-through past
   * its region lies inside the route holding it, closes there (`close`
   * true), as at its last route's end. Null with Play all routes off, for
   * a route of the span's own decision, or where no decision between is
   * either: the span's `result` acts.
   */
  function spanReturn(
    frame: Frame,
    then: SpanRef,
  ): { decision: ResolvedDecision; close: boolean } | null {
    if (!settings.playAllRoutes) return null;
    let at = frame.decision;
    for (
      let depth = 0;
      at !== then.decision && at >= 0 && depth <= 2 * decisions.length;
      depth += 1
    ) {
      const decision = decisions[at];
      if (nextAutoRoute(decision) >= 0 && !isWhole(decision))
        return { decision, close: false };
      if (decision.continuingRoute < 0 && closesInside(decision))
        return { decision, close: true };
      at = ledFrom(decision);
    }
    return null;
  }

  /**
   * Records `frame`, or with null forgets, the route the reader is inside
   * between-only span `ref` from (`betweenIn`). The walk's steps read it,
   * so a change forgets the sound's and the pictures' answers.
   */
  function noteBetweenIn(ref: SpanRef, frame: Frame | null): void {
    const key = spanKey(ref);
    const known = betweenIn.get(key)?.frame;
    noteUndo(betweenIn, key);
    if (frame === null) {
      if (known === undefined) return;
      betweenIn.delete(key);
    } else {
      if (known?.decision === frame.decision && known.route === frame.route)
        return;
      betweenIn.set(key, {
        ref,
        frame: { decision: frame.decision, route: frame.route },
      });
    }
    sound?.invalidate();
    pictures?.invalidate();
  }

  /**
   * The reader lands on item `index` (reading, a walk, a jump or a
   * restore; the open frames already the landing's). Each between-only
   * span noted (`betweenIn`) is forgotten unless the item lies in it, or
   * `walked` (a wheel step) and the item is the last item of the route
   * noted, whose frame is open: the step back out of the span, from which
   * a step forward goes into it again. A landing elsewhere leaves the
   * span, so the walk past it agrees with reading on again. Then, for
   * each between-only span holding the item, the open frame whose route
   * leads into it is noted as the route the reader is inside it from
   * (`noteBetweenIn`).
   */
  function noteBetweenAt(index: number, walked = false): void {
    if (!hasBetween) return;
    for (const { ref, frame } of [...betweenIn.values()]) {
      const span = spanOf(ref);
      if (index >= span.startIndex && index <= span.endIndex) continue;
      const route = decisions[frame.decision].routes[frame.route];
      const open = stack.some(
        (at) => at.decision === frame.decision && at.route === frame.route,
      );
      if (walked && open && index === route.endIndex) continue;
      noteBetweenIn(ref, null);
    }
    for (const frame of stack) {
      const then = decisions[frame.decision].routes[frame.route].then;
      if (then === undefined) continue;
      for (const ref of chainOf(then)) {
        const span = spanOf(ref);
        if (span.between && index >= span.startIndex && index <= span.endIndex)
          noteBetweenIn(ref, frame);
      }
    }
  }

  /** The key of span `ref` in `enteredBy`. */
  function spanKey(ref: SpanRef): string {
    return `${String(ref.decision)}:${String(ref.span)}`;
  }

  /**
   * The route that led into span `ref` (`enteredBy`: by reading, or by
   * where a walk, a jump or a restore landed), else the one the story says
   * (`spanLead`).
   */
  function leadInto(ref: SpanRef): Frame | null {
    return enteredBy.get(spanKey(ref)) ?? spanLead(ref);
  }

  /**
   * Records `frame` as the route that led into span `ref` (`enteredBy`).
   * The walk's way back through a span reads it (`lastPickJoin`), so a
   * change forgets the sound's and the pictures' answers.
   */
  function noteLead(ref: SpanRef, frame: Frame): void {
    const key = spanKey(ref);
    const known = enteredBy.get(key);
    if (known?.decision === frame.decision && known.route === frame.route)
      return;
    noteUndo(enteredBy, key);
    enteredBy.set(key, { decision: frame.decision, route: frame.route });
    sound?.invalidate();
    pictures?.invalidate();
  }

  /**
   * Each open frame whose route has `then` leads into every span of its
   * chain (`noteLead`), outermost first, so a route nested in another that
   * leads into the same span wins (docs/plan.md Phase 61 item 13c). Called
   * on the frames a walk or a jump leaves, so the span it lands in keeps
   * the route the reader was in, and on the frames it lands in, so a route
   * walked or jumped into is the lead from then on. A restore notes its
   * saved frames, and a reload on a decision offered again over a span's
   * end works out that span's lead (`noteOverLead`).
   */
  function noteLeads(): void {
    // A decision offered again over a span's end (`spanReturn`) has the
    // routes holding it open again: the reader stands at the span's end,
    // not in those routes, so they lead into nothing yet.
    if (
      pendingChoice?.over !== undefined &&
      pendingChoice.via < 0 &&
      pendingChoice.walk === undefined
    )
      return;
    for (const frame of stack) {
      const then = decisions[frame.decision].routes[frame.route].then;
      if (then === undefined) continue;
      for (const ref of chainOf(then)) noteLead(ref, frame);
    }
  }

  /**
   * The decision a reading reached `decision` from, one step out
   * (docs/plan.md Phase 61 item 13b): for a decision inside a span, the
   * decision of the route that led into that span (`leadInto`, as
   * `endSpan` reopens it), which may lie deeper than the span's own
   * decision; otherwise, or for a span no route leads into, its `parent`.
   */
  function ledFrom(decision: ResolvedDecision): number {
    if (decision.holderSpan >= 0) {
      const lead = leadInto({
        decision: decision.parent,
        span: decision.holderSpan,
      });
      if (lead !== null && lead.decision !== decision.index)
        return lead.decision;
    }
    return decision.parent;
  }

  /**
   * Whether a nested pure choice's fall-through past its menu region lies
   * inside the route holding it (`closeIfPureAndComplete` reads on there
   * rather than ending that route).
   */
  function closesInside(decision: ResolvedDecision): boolean {
    if (decision.parent < 0) return false;
    return regionEnd(decision) + 1 <= holderEnd(decision);
  }

  /**
   * One wheel notch along the story (`direction` -1 back, +1 forward; header,
   * "Timeline"), onto seen screens only: back passes over unseen screens to
   * the nearest seen one (`seenBehind`), forward stops before an unseen one.
   * Decision (docs/plan.md Phase 4): a step during skip exits skip mode AND
   * performs the step; a step with nowhere to go still ends skip, and the
   * item left behind gets its normal timing — or, skip armed on a choice
   * (Phase 43), the choice stays open with the mode off.
   */
  function stepWalk(direction: -1 | 1): void {
    const here = currentScreen();
    const target =
      jumpStep(here, direction) ??
      (direction < 0 ? seenBehind(here) : seenAhead(here));
    if (target === null || !screenSeen(target)) {
      if (skipping) {
        exitSkip();
        emit();
      } else if (skipArmed) {
        skipArmed = false;
        reportSkip(); // no state moved: the flip is the only news
      }
      return;
    }
    // A walk through a choice screen into its route enters that route.
    if (here.kind === "choice" && target.kind === "item" && here.next >= 0)
      enterStray(here.decision, here.next);
    showScreen(target, "walk");
  }

  /** Sorted view of the seen set (`visitedList`, `exportContext`). */
  function visitedSorted(): number[] {
    return [...visited].sort((a, b) => a - b);
  }

  /**
   * Restores a stored context: seen set, played and completed routes, last
   * picks, open stack, and the cursor at `lastShown` — everything but the
   * open choice (`reopenChoice`). Indices outside this manifest are dropped — a save
   * made against different content must degrade to playing, not to a cursor
   * off the end. The seen edge comes back with the seen set: `highestSeen`
   * is the restored maximum, not the landing item — otherwise a resumed
   * reader would find the wheel's forward ceiling (and the persisted
   * frontier) shrunk down to wherever the reading happened to sit.
   * `logJoins` (a restore, not a load) logs the items the context adds to
   * the seen set (`seenSince`), so persistence writes them.
   */
  function applyContext(context: MachineContext, logJoins: boolean): void {
    const next = new Set<number>();
    let seenMax = -1;
    for (const index of context.visited ?? []) {
      const value = asIndex(index, -1);
      if (value >= 0 && value < count) {
        next.add(value);
        if (value > seenMax) seenMax = value;
      }
    }
    if (logJoins) {
      for (const index of next) if (!visited.has(index)) seenLog.push(index);
    }
    visited.clear();
    for (const index of next) visited.add(index);
    highestSeen = seenMax;
    played.clear();
    for (const entry of context.playedRoutes ?? []) {
      const decisionIndex = asIndex(entry?.decision, -1);
      if (decisionIndex < 0 || decisionIndex >= decisions.length) continue;
      for (const routeIdx of entry.routes ?? []) {
        const value = asIndex(routeIdx, -1);
        if (value >= 0 && value < decisions[decisionIndex].routes.length) {
          playedOf(decisionIndex).add(value);
        }
      }
    }
    // Completed routes restore with the same validation, and each only as
    // its route now ends (`reachedEnd`): a completion whose route end the
    // restored seen set has not reached, as after the route was extended to
    // a new end, is dropped while its played mark stays. Nested decisions
    // are checked first, so an enclosing route's check reads their filtered
    // completions. The field is newer than the rest of the context: a
    // legacy save carries none, and its known played routes say nothing
    // about completions — so the restore treats NOTHING as completed (the
    // conservative reading: the return row just stays hidden until the
    // reader finishes the continuing route once, rather than offering a
    // return to an end they may never have reached).
    const storedCompleted = new Map(
      validRouteSets(context.completedRoutes).map((set) => [
        set.decision,
        set.routes,
      ]),
    );
    completed.clear();
    for (const decision of innerFirst) {
      for (const routeIdx of storedCompleted.get(decision.index) ?? []) {
        if (reachedEnd(decision, routeIdx))
          completedOf(decision.index).add(routeIdx);
      }
    }
    // The played-this-pass record; an older save without one reads as its
    // cumulative played routes (the flow it had then).
    restorePass(validRouteSets(context.passRoutes ?? context.playedRoutes));
    passBase = null;
    lastPick.clear();
    cameFrom.clear();
    sound?.invalidate(); // a new seen set and new picks
    pictures?.invalidate();
    for (const frame of Array.isArray(context.lastPicks)
      ? context.lastPicks
      : []) {
      const decisionIndex = asIndex(frame?.decision, -1);
      const routeIdx = asIndex(frame?.route, -1);
      if (decisionIndex < 0 || decisionIndex >= decisions.length) continue;
      if (routeIdx < 0 || routeIdx >= decisions[decisionIndex].routes.length)
        continue;
      lastPick.set(decisionIndex, routeIdx);
    }
    stack.length = 0;
    enteredBy.clear();
    betweenIn.clear();
    for (const frame of context.stack ?? []) {
      const decisionIndex = asIndex(frame?.decision, -1);
      const routeIdx = asIndex(frame?.route, -1);
      if (decisionIndex < 0 || decisionIndex >= decisions.length) continue;
      if (routeIdx < 0 || routeIdx >= decisions[decisionIndex].routes.length) {
        continue;
      }
      stack.push({ decision: decisionIndex, route: routeIdx });
    }
    pendingChoice = null;
    cursor = clamp(asIndex(context.lastShown, 0), 0, count - 1);
    // A timed item is no place to land (a save from an older player, or a
    // folder that has timed it since): its stop, with the stop's frames
    // when the way back went through a join. A choice stays where it is.
    if (context.choice === undefined && timedAt[cursor]) {
      const stop = stopFor(cursor);
      if (stop.crossed) {
        stack.length = 0;
        for (const frame of framesAround(stop.index, true)) stack.push(frame);
      }
      for (const timed of stop.passed) markShown(timed);
      cursor = stop.index;
    }
    // The restored frames lead into their spans (`noteLeads`, items 13b
    // and 13c): the save keeps them, so a span's end walks out through the
    // route that led in after a reload too, and a jump into a span from a
    // route leading into it takes that route.
    noteLeads();
    noteBetweenAt(cursor);
    // The routes and spans around the landing item that the saved frames
    // leave out were strayed into (not on a choice: its decision's frames
    // are closed).
    strays.clear();
    if (context.choice === undefined) noteStrays(cursor);
    restoreFollowing(context.following);
    // The landing item is shown, so it counts as seen.
    markShown(cursor);
  }

  /**
   * Whether a restored completion of route `routeIdx` of `decision` holds
   * for this manifest (docs/content-format.md, "Branches"): completion is of
   * the route as it now ends. Live play completes a route by stepping off
   * its `end` item, which is then seen, or by leaving it past that end
   * through a decision nested directly in it — a join at its `continueAt`
   * (`join`) or a pure choice's close at its fall-through
   * (`closeIfPureAndComplete`) beyond the route's end. So the completion
   * holds when the end item is seen, or when such a decision is passed
   * (`decisionPassed`, over its completions already checked). A route
   * extended to a new, unseen end fails both.
   */
  function reachedEnd(decision: ResolvedDecision, routeIdx: number): boolean {
    const route = decision.routes[routeIdx];
    // A route with `then` completes at its last span's end, and only there;
    // one going on to a between-only span of its decision completes at its
    // own end when the span is skipped, and has passed that end when it
    // was read.
    if (route.then !== undefined && !betweenOf(decision, route)) {
      const chain = chainOf(route.then);
      return visited.has(spanOf(chain[chain.length - 1]).endIndex);
    }
    if (visited.has(route.endIndex)) return true;
    return nestedIn[decision.index].some(
      (inner) =>
        inner.afterIndex >= route.startIndex &&
        inner.afterIndex <= route.endIndex &&
        (inner.continuingRoute >= 0
          ? inner.continueAt
          : regionEnds[inner.index] + 1) > route.endIndex &&
        decisionPassed(inner),
    );
  }

  /**
   * Stored route sets checked against this manifest — unknown decisions and
   * routes dropped — sorted and frozen.
   */
  function validRouteSets(
    raw: readonly RouteSet[] | undefined,
  ): readonly RouteSet[] {
    const map = new Map<number, Set<number>>();
    for (const entry of Array.isArray(raw) ? raw : []) {
      const decisionIndex = asIndex(entry?.decision, -1);
      if (decisionIndex < 0 || decisionIndex >= decisions.length) continue;
      for (const routeIdx of Array.isArray(entry.routes) ? entry.routes : []) {
        const value = asIndex(routeIdx, -1);
        if (value >= 0 && value < decisions[decisionIndex].routes.length) {
          const set = map.get(decisionIndex) ?? new Set<number>();
          set.add(value);
          map.set(decisionIndex, set);
        }
      }
    }
    return routeSets(map);
  }

  /**
   * The resume's open choice: a stored `choice` whose decision this
   * manifest has is up again over the landing — a re-offer when the
   * landing is the last item of one of its routes — as a live choice,
   * drawn as reading draws it (`drawnOf`).
   */
  function reopenChoice(context: MachineContext): void {
    const decisionIndex = asIndex(context.choice, -1);
    if (decisionIndex < 0 || decisionIndex >= decisions.length) return;
    const decision = decisions[decisionIndex];
    // A save of a player that asked at every test (before 1.24.0): the
    // answer is known, so reading goes on from under its screen.
    if (isAnswered(decision)) {
      stack.length = 0;
      for (const frame of framesAround(cursor)) stack.push(frame);
      return;
    }
    // A re-offer by a route going back stands at that route's last item
    // (`returnToChoice`), whatever of the decision's ends lies there too,
    // and so does one of a choice followed whole, wherever its reach ended.
    const step = stepOf(itemScreen(cursor));
    const away =
      whole() &&
      cursor !== decision.afterIndex &&
      (spanAt[cursor] ?? null) === null &&
      ![...decision.routes, ...decision.shared].some(
        (span) => span.endIndex === cursor,
      );
    const back =
      away ||
      (step?.kind === "choice" &&
        step.decision === decisionIndex &&
        goesBackTo(step));
    const via = back
      ? BACK_VIA
      : cursor === decision.afterIndex
        ? -1
        : [...decision.routes, ...decision.shared].findIndex(
            (span) => span.endIndex === cursor,
          );
    // A re-offer from an enclosing decision's span stands over its end.
    const span = via < 0 && !back ? (spanAt[cursor] ?? null) : null;
    const over =
      back ||
      (span !== null &&
        span.decision !== decisionIndex &&
        spanOf(span).endIndex === cursor)
        ? cursor
        : undefined;
    closeFramesFor(decisionIndex);
    pendingChoice = {
      decision: decisionIndex,
      continueOption: offersContinue(decision),
      via,
      ...(over === undefined ? {} : { over }),
    };
    if (over !== undefined && span !== null) {
      // The restored frames are those around the decision offered again,
      // not the ones that led in (`noteLeads`).
      enteredBy.clear();
      sound?.invalidate();
      pictures?.invalidate();
      noteOverLead(decisionIndex, span, new Set());
    }
    // Drawn where reading draws it (`drawnOf`): a `"return"` route's or
    // shared span's re-offer over its decision's `after` item.
    cursor = drawnOf(currentScreen());
  }

  /**
   * After a reload on decision `offered`, offered again over the end of
   * span `ref` (`reopenChoice`), the route that led into the span, which
   * the save does not keep (its frame closed at the span's end): a lead
   * from whose decision the walk out (`spanReturn`, through `ledFrom`)
   * reaches `offered`, the one the last picks say first (`pickedWay`). A
   * span holding a decision on that walk gets its lead the same way first
   * (`visiting` stops a loop). Whether one was found.
   */
  function noteOverLead(
    offered: number,
    ref: SpanRef,
    visiting: Set<string>,
  ): boolean {
    const key = spanKey(ref);
    if (enteredBy.has(key)) return true;
    if (visiting.has(key)) return false;
    visiting.add(key);
    const reaches = (lead: Frame): boolean => {
      for (
        let at = lead.decision, depth = 0;
        at >= 0 && at !== ref.decision && depth <= 2 * decisions.length;
        depth += 1
      ) {
        if (at === offered) return true;
        const decision = decisions[at];
        if (decision.holderSpan >= 0)
          noteOverLead(
            offered,
            { decision: decision.parent, span: decision.holderSpan },
            visiting,
          );
        at = ledFrom(decision);
      }
      return false;
    };
    const all = leads[ref.decision][ref.span];
    const picked = (frame: Frame): boolean =>
      pickedWay({
        from: itemScreen(
          decisions[frame.decision].routes[frame.route].endIndex,
        ),
        ...frame,
      });
    const lead =
      all.find((frame) => picked(frame) && reaches(frame)) ??
      all.find((frame) => reaches(frame));
    if (lead === undefined) return false;
    noteLead(ref, lead);
    return true;
  }

  /**
   * The route-play context without the seen set (`Machine.exportPlace`):
   * every field is bounded by the manifest's decisions, never by how much
   * has been read.
   */
  function exportPlace(): MachinePlace {
    // A timed item is no place to stop: the place is the stop before it,
    // with that stop's frames when it lies past a join (`stopFor`).
    const stop =
      pendingChoice === null && timedAt[cursor] ? stopFor(cursor) : null;
    const frames =
      stop?.crossed === true ? framesAround(stop.index) : openFrames();
    return Object.freeze({
      // A choice drawn elsewhere than it stands (`drawnOf`) saves the end
      // it stands at, so a reload offers it from there again
      // (`reopenChoice`), as a save before 1.18.0 did.
      lastShown:
        pendingChoice === null
          ? (stop?.index ?? cursor)
          : anchorOf(currentScreen()),
      stack: Object.freeze(
        frames.map((frame) =>
          Object.freeze({ decision: frame.decision, route: frame.route }),
        ),
      ),
      playedRoutes: routeSets(played),
      // The Phase 18 completion tracking: which routes were played through
      // to their end. Exported alongside `playedRoutes` even when empty —
      // an ABSENT field (a save written before this shape) restores
      // conservatively: nothing reads as completed, so the return row stays
      // hidden until the continuing route is finished once in the new
      // session.
      completedRoutes: routeSets(completed),
      // Played this pass (docs/plan.md Phase 22): the flow's record.
      passRoutes: passNow(),
      // The timeline's last picks (docs/plan.md Phase 27).
      lastPicks: exportPicks(),
      // The open choice however it opened, a walked-to one included: a
      // reload shows it again as a live choice (`reopenChoice`).
      ...(pendingChoice === null ? {} : { choice: pendingChoice.decision }),
      ...exportFollowing(),
    });
  }

  /** The open route frames, outermost first (`Machine.openFrames`). */
  function openFrames(): ContextFrame[] {
    return stack.map((frame) => ({
      decision: frame.decision,
      route: frame.route,
    }));
  }

  /** The last picks as JSON-safe frames, by decision. */
  function exportPicks(): readonly ContextFrame[] {
    return Object.freeze(
      [...lastPick.entries()]
        .sort((a, b) => a[0] - b[0])
        .map(([decision, route]) => Object.freeze({ decision, route })),
    );
  }

  return {
    getState() {
      return state;
    },

    visualIndex() {
      return visualAt(cursor);
    },

    visualIndexAt(index) {
      return index >= 0 && index < count ? visualAt(index) : index;
    },

    layersIndex() {
      return layersAt(cursor);
    },

    layersIndexAt(index) {
      return index >= 0 && index < count ? layersAt(index) : -1;
    },

    pathBack(index) {
      return index >= 0 && index < count ? itemBefore(index) : -1;
    },

    visitedList() {
      return visitedSorted();
    },

    exportContext() {
      const { lastShown, ...rest } = exportPlace();
      return Object.freeze({ lastShown, visited: visitedSorted(), ...rest });
    },

    exportPlace,

    openFrames() {
      return Object.freeze(openFrames().map((frame) => Object.freeze(frame)));
    },

    walkedChoice() {
      return pendingChoice?.walk !== undefined;
    },

    seenSince(from) {
      return Object.freeze(seenLog.slice(Math.max(0, Math.trunc(from) || 0)));
    },

    importContext(context) {
      if (destroyed || count === 0) return;
      cancelAutoPick();
      applyContext(context, true);
      // Its open choice is left unanswered: the reader stands in the routes
      // around the item under it, whose end offers it again.
      if (context.choice !== undefined) {
        reopenChoice(context); // which also works out a span's way in
        pendingChoice = null;
        openStack(framesAround(cursor));
      }
      skipping = false; // a restore is manual navigation, like `goTo()`
      skipArmed = false; // and leaves any choice unanswered
      // UNSETTLED arrival: the item replays under its hold.
      showItem(cursor, "nav", "jump");
    },

    subscribe(listener) {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },

    arrival() {
      return arrival;
    },

    targetSound() {
      if (soundFor?.arrival !== arrival)
        soundFor = { arrival, target: resolveSound() };
      return soundFor.target;
    },

    advance() {
      if (destroyed || count === 0) return;
      if (autoPick !== null) {
        finishAutoPick(false); // Space takes the auto-pick now
        return;
      }
      // Only the choice's own inputs answer it, a walked-to one included.
      if (pendingChoice !== null) return;
      if (skipPlaysVideo()) {
        // Space while skip plays a video (`skipPlaysVideos`, docs/plan.md
        // Phase 18) aborts the video and the burst carries on: the dwell
        // elapses now, so the step is skip's own (never-reveal included).
        cancelTimer();
        runSkip();
        return;
      }
      if (skipping) {
        // Space during skip exits skip mode AND stops on the current item:
        // exiting leaves it unset, and this press settles it in place
        // (the reader meant "stop here", not "step past this one"). In
        // auto-forward the stop also returns to manual (docs/plan.md Phase
        // 18), so the next press steps instead of only turning auto off.
        // The flag drops first, so nothing below arms a hold, and is
        // reported last: the skip pill (the emit's report) comes first.
        const wasAuto = autoAdvance;
        autoAdvance = false;
        exitSkip();
        settled = true;
        cancelTimer();
        // A timed item is no place to stop: the press goes on from it.
        if (timedAt[cursor]) moveForward();
        else if (whole() && relevantDecision(cursor) >= 0) goForward("read");
        else if (whole() || !fireDecision("read")) emit();
        if (wasAuto) reportAuto(false);
        return;
      }
      if (autoAdvance && timedAt[cursor]) {
        // Space on a timed item ends it at once (docs/content-format.md,
        // "Timing"): in auto-forward too, which the press turns off.
        setAutoFlag(false);
        settled = true;
        cancelTimer();
        moveForward();
        return;
      }
      if (autoAdvance && partMovesOn()) {
        // So on a part that moves on by itself (a timed part, a `{nw}`
        // line's last): the press ends it, and turns auto-forward off.
        setAutoFlag(false);
        stepPart();
        return;
      }
      if (autoAdvance) {
        // Space during auto-forward returns to manual (docs/plan.md Phase
        // 18): auto turns off and the reader stays on this item — the press
        // does not also step, the next one does (the manual rule below).
        // The item keeps its settled state; only the pending hold goes.
        setAutoFlag(false);
        cancelTimer();
        return; // no state moved: no emit (the flip has its own report)
      }
      // A line in parts (docs/plan.md Phase 66 item 6): the press shows the
      // next part, a timed one's sooner; on the last it steps on as ever.
      if (linePart !== null && linePart.index < linePart.parts.length - 1) {
        showPart(linePart.index + 1);
        return;
      }
      // Immediate-complete (docs/plan.md Phase 16): one press = one step.
      // The press marks the item done and falls through to moveForward(),
      // which fires any decision before stepping.
      if (!settled) {
        settled = true;
        cancelTimer();
      }
      // Video segments (docs/plan.md Phase 49): on the last item of a
      // video's chain, while the stage plays it, the press steps to the
      // next segment instead; with none left it moves on as ever. Only
      // this manual branch steps: every branch above returned first. A
      // timed item steps no segment: the press ends it.
      const stage = timedAt[cursor] ? null : segmentStage();
      const next = stage === null ? -1 : nextSegment(stage);
      if (next >= 0) {
        showSegment(next);
        return;
      }
      moveForward();
    },

    segmentForward() {
      arrowStep(nextSegment);
    },

    segmentBack() {
      arrowStep(previousSegment);
    },

    wheelBack() {
      if (destroyed || count === 0) return;
      stepWalk(-1);
    },

    wheelForward() {
      if (destroyed || count === 0) return;
      stepWalk(1);
    },

    toggleSkip() {
      if (destroyed || count === 0) return;
      if (pendingChoice !== null) {
        // On a choice (docs/plan.md Phase 43): arm or disarm for after the
        // answer; nothing moves and no state changes, so no emit.
        skipArmed = !skipArmed;
        reportSkip();
        return;
      }
      if (skipping) {
        exitSkip(); // tab again: manual off, normal timing from here
      } else {
        // Nothing seen ahead (a fresh start, or standing on the last seen
        // item) or nothing ahead at all: the press does nothing.
        if (!skipCanStart()) return;
        skipping = true;
        timedShown = false;
        spanSkip = false; // the reader's own burst
        beginItem(); // the current item gets a fresh dwell too
      }
      emit();
    },

    jumpToEnd() {
      if (destroyed || count === 0) return;
      // The furthest point read; already there, nothing to do. A timed item
      // there is no place to stop: the stop before it is the end.
      if (highestSeen < 0 || cursor === highestSeen) return;
      let end: Screen = itemScreen(highestSeen);
      if (timedAt[highestSeen]) end = seenBehind(end) ?? end;
      if (pendingChoice === null && end.kind === "item" && end.index === cursor)
        return;
      if (whole()) {
        endDetours();
        following = { ...following, jumps: [] };
        jumpsBehind = 0;
      }
      showScreen(end, "jump");
    },

    showChoice(decisionIndex) {
      if (destroyed || count === 0) return;
      const decision = decisions[decisionIndex];
      if (decision === undefined || !reachedDecisions()[decision.index]) return;
      if (whole()) {
        endDetours();
        following = { ...following, jumps: [] };
        jumpsBehind = 0;
      }
      showScreen(
        {
          kind: "choice",
          decision: decision.index,
          next: pickFor(decision),
          via: -1,
        },
        "jump",
      );
    },

    enterSpan(decisionIndex, spanIdx) {
      if (destroyed || count === 0) return;
      const decision = decisions[decisionIndex];
      if (decision === undefined || !reachedDecisions()[decision.index]) return;
      const span = Number.isInteger(spanIdx)
        ? decision.shared[spanIdx]
        : undefined;
      if (span === undefined) return;
      const stop = landingAt(span.startIndex); // a timed opening's stop
      enterRoutesAround(stop, true);
      showItem(stop, "advance", "jump");
    },

    enterAt(index) {
      if (destroyed || count === 0) return;
      if (!Number.isInteger(index) || index < 0 || index >= count) return;
      const stop = landingAt(index); // a timed item's stop
      const fresh = !visited.has(stop);
      enterRoutesAround(stop, true);
      showItem(stop, fresh ? "advance" : "nav", "jump");
    },

    jumpToUnseen() {
      if (destroyed || count === 0) return;
      const found = unseenTarget();
      if (found < 0) return;
      // A timed item's stop, from which reading on shows it.
      const target = landingAt(found);
      enterRoutesAround(target, false);
      // A read of new content, so its media plays wherever the edge is.
      showItem(target, "advance", "jump");
    },

    hasEarlierUnseen() {
      if (destroyed || count === 0 || visited.size >= count) return false;
      const scope = unseenScope();
      for (let index = 0; index < cursor; index += 1) {
        if (!reachableUnseen(index, scope)) continue;
        if (!framesAround(index).some(declined)) return true;
      }
      return false;
    },

    goTo(index) {
      if (destroyed || count === 0) return;
      if (pendingChoice !== null) return; // a choice owns the timeline
      // A bookmark always points at content the reader had reached, but the
      // list outlives the moment it was written, so clamp defensively to
      // seen content `[0, highestSeen]`: unseen items must be entered by
      // advance() or choose() rather than consumed by a jump. (The cursor
      // may move either way — backward, or forward back to the edge of what
      // has been shown.)
      skipping = false; // manual navigation ends skip mode
      const target = clamp(index, 0, Math.max(0, highestSeen));
      const stop = landingAt(target); // a timed item's stop
      if (whole()) {
        endDetours();
        keep({ ...recordAt(stop, true), jumps: [] });
      }
      showItem(stop, "nav", "jump");
    },

    choose(routeIdx, source, picks) {
      if (destroyed || count === 0 || pendingChoice === null) return;
      const decision = decisions[pendingChoice.decision];
      if (!Number.isInteger(routeIdx) || routeIdx < 0) return;
      if (routeIdx >= decision.routes.length) return;
      cancelAutoPick(); // the reader's own pick wins over play-all's
      // The route the wheel walked back out of, taken again.
      const again =
        passBase !== null && lastPick.get(decision.index) === routeIdx;
      leaveChoice();
      // The answered decision's open frames close first — a no-op after a
      // fired open, but it keeps a re-entry into the reader's own route
      // from double-pushing the frame.
      closeFramesFor(decision.index);
      // A burst the decision stopped never restarts by itself (docs/plan.md
      // Phase 16); skip armed on the choice (Tab, Phase 43) starts on the
      // route's first item (`showItem`).
      enterRoute(decision, routeIdx, source === "map" ? "jump" : "read", picks);
      if (whole() && !again && decision.routes[routeIdx].returnTo !== undefined)
        following = {
          ...following,
          asked: { decision: decision.index, route: routeIdx },
        };
      settleArm();
    },

    chooseContinue() {
      if (destroyed || count === 0) return;
      const pending = pendingChoice;
      if (pending === null || !pending.continueOption) return;
      const decision = decisions[pending.decision];
      if (decision.continueAt < 0) return;
      cancelAutoPick();
      leaveChoice();
      // Joining the aftermath replays none of the continuing route's items,
      // so the route is not marked played by this.
      if (whole()) leaveFollowed(decision);
      else join(decision, "read");
      settleArm();
    },

    mediaEnded() {
      // During skip a video never plays (the renderer shows the poster), so
      // media-end events are irrelevant; guard against a straggler.
      if (destroyed || count === 0 || settled || skipping) return;
      const item = items[cursor];
      if (item.type !== "video") return;
      // A background (`holdSeconds`) video and a video under a text chain
      // loop freely: their `ended` events gate nothing, so they are dropped
      // rather than counted; so does a video timed in seconds.
      if (item.holdSeconds !== undefined || !countsPasses(cursor)) return;
      endedCount += 1;
      // A pass completed while the help screen is up is counted but does
      // not move: the machine is frozen, and resume() re-arms the wait
      // for this item (Phase 13b).
      if (holdElapsed && mediaGateSatisfied() && !paused) moveForward();
    },

    setVideoClock(clock) {
      videoClock = clock;
    },

    setSkipStage(stage) {
      skipStage = stage;
    },

    skipPainted(at) {
      if (!skipping || timer === null) return;
      const spent = Math.max(0, settings.skipDwellMs - SKIP_PAINTED_MS);
      armTimer(Math.max(at, Date.now() - spent));
    },

    setSettings(next) {
      const wasSkipVideo = skipPlaysVideo();
      const wasPlayAll = settings.playAllRoutes;
      settings = { ...next }; // caller keeps owning its object
      if (settings.playAllRoutes !== wasPlayAll) {
        overAt = -1; // a choice passed there is asked with the setting off
        // No route is being followed in the other mode; what was is kept
        // for the way back.
        if (hasTests && count > 0) {
          if (whole()) unpark();
          else park();
        }
        // The walk's steps off an ending route follow the setting
        // (`endingJoin`), and so do its tables.
        joinsInto = null;
        passesTo = null;
        sound?.invalidate();
        pictures?.invalidate();
      }
      if (destroyed || count === 0) return;
      // `skipVideo` is derived from the settings: tell the renderer when a
      // toggle mid-burst starts or stops the video under the cursor.
      if (skipPlaysVideo() !== wasSkipVideo) emit();
      // Play all routes turned off mid-countdown: the choice waits instead.
      // Turned on over a live choice (not one the wheel walked onto):
      // play-all answers it, counting down from the next resume.
      if (autoPick !== null && !settings.playAllRoutes) {
        cancelAutoPick();
        emit();
      } else if (autoPick === null && autoPickLiveChoice()) {
        emit();
      }
      // An ending route's end has its card only with Play all routes off.
      if (
        settings.playAllRoutes !== wasPlayAll &&
        (state.endCard === undefined) !== (snapshot().endCard === undefined)
      )
        emit();
      retime();
    },

    setWords(next) {
      words = next;
      soundFor = null; // the voice may be another language's now
      if (destroyed || count === 0) return;
      // A line in parts is cut as the new language's text is, at the part
      // it had reached or its last.
      if (linePart !== null) {
        const now = partsAt(cursor);
        linePart =
          now === null
            ? null
            : {
                parts: now.parts,
                index: Math.min(linePart.index, now.parts.length - 1),
              };
      }
      emit();
      retime();
    },

    setVoiceAudible(audible) {
      if (audible === voiceAudible) return;
      voiceAudible = audible;
      if (destroyed || count === 0) return;
      retime();
    },

    setSpokenHold(index, untilMs) {
      spokenHold = untilMs === null ? null : { index, until: untilMs };
      if (destroyed || count === 0) return;
      retime();
    },

    setAutoAdvance(on) {
      setAutoFlag(on);
      if (destroyed || count === 0 || paused) return;
      if (on) {
        // Arm what is left of the current item's hold, measured from when
        // it first appeared (docs/plan.md Phase 20): an item already up
        // past its hold moves on at the next tick, a settled one included
        // (Phase 43); a line in parts measures from its part. Skip's dwell
        // is already running.
        if (!skipping) armHold(linePart === null ? itemShownAt : partShownAt);
      } else if (!skipping && !clockRuns()) {
        // Manual: no pending hold; skip's dwell keeps running, and so does
        // a timed item's clock.
        cancelTimer();
      }
    },

    isAutoAdvance() {
      return autoAdvance;
    },

    onAutoAdvanceChange(listener) {
      autoListeners.add(listener);
      return () => {
        autoListeners.delete(listener);
      };
    },

    onSkipChange(listener) {
      skipListeners.add(listener);
      return () => {
        skipListeners.delete(listener);
      };
    },

    pause() {
      if (destroyed) return;
      // A timed item's clock stops with the menu, and runs on from there.
      if (!paused && timer !== null && !skipping && clockRuns())
        timedShownMs = Date.now() - timerArmedAt;
      paused = true;
      cancelTimer();
      if (autoPickTimer !== null) scheduler.cancel(autoPickTimer);
      autoPickTimer = null;
    },

    resume() {
      if (destroyed || !paused) return;
      paused = false;
      if (autoPick !== null) {
        armAutoPick(); // the phase restarts fresh
        emit();
      }
      // The wait restarts fresh, settled or not (interface docs); a timed
      // item's clock runs what it had left.
      const shown = timedShownMs;
      timedShownMs = null;
      armHold(shown === null ? undefined : Date.now() - shown);
    },

    destroy() {
      destroyed = true;
      cancelTimer();
      cancelAutoPick();
      listeners.clear();
      autoListeners.clear();
      skipListeners.clear();
    },
  };
}
