/**
 * What `decode()` answers for a picture the fake page holds decoded: over
 * already, so what waits on it goes on in the same task.
 */
export const DECODED = {
  then: (done?: () => unknown) => Promise.resolve(done?.()),
  catch: () => Promise.resolve(),
} as unknown as Promise<void>;
