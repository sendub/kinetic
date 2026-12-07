// The test-only time scale (docs/plan.md Phase 62 item 7; docs/
// verify-player.md): a test launcher may set `window.KINETIC_TEST_TIME_SCALE`
// before the player starts (player/scripts/testing/testtime.mjs), as it
// sets the sound flag, to a number above 0 and at most 1. The player then
// multiplies three waits by it: the auto-forward text hold (machine.ts
// `timeScale`), the Play all countdown (the same) and the wait for a spoken
// line being generated (spoken.ts `timeScale`). Media, voice lines and
// every other timer keep their real lengths. main.ts reads it once, at
// boot. Readers never set it, and nothing in a game folder or the page's
// address does: without it, or with anything else in it, the scale is 1.

declare global {
  // Test only: player/scripts/testing/testtime.mjs sets it.
  var KINETIC_TEST_TIME_SCALE: unknown;
}

/** The scale `flag` asks for: a number above 0 and at most 1, else 1. */
export function testTimeScale(flag: unknown): number {
  return typeof flag === "number" && flag > 0 && flag <= 1 ? flag : 1;
}
