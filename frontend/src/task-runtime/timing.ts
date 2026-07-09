/**
 * Monotonic-clock timing for cognitive tasks (NFR-6).
 *
 * Reaction time is measured client-side with a monotonic clock so network
 * jitter and wall-clock adjustments cannot corrupt trial metrics. The clock
 * is injectable so tests can advance time deterministically without touching
 * global state.
 */

export type Clock = () => number;

/**
 * Default clock prefers `performance.now()` (monotonic, high-resolution) and
 * only falls back to `Date.now()` when the performance API is unavailable.
 */
export const defaultClock: Clock = () => {
  if (typeof performance !== "undefined" && typeof performance.now === "function") {
    return performance.now();
  }
  return Date.now();
};

export interface Timer {
  /** Mark the start of a measurement. Calling twice resets the origin. */
  start(): void;
  /** Milliseconds since `start()`, or 0 if never started. */
  elapsed(): number;
  /** Clear the start marker so the next `elapsed()` returns 0. */
  reset(): void;
}

/**
 * Create a stateful timer backed by an injectable clock. The timer object is
 * intentionally stateful (it tracks an origin); data returned from `elapsed()`
 * is a plain number.
 */
export function createTimer(clock: Clock = defaultClock): Timer {
  let origin: number | null = null;

  return {
    start() {
      origin = clock();
    },
    elapsed() {
      return origin === null ? 0 : clock() - origin;
    },
    reset() {
      origin = null;
    },
  };
}
