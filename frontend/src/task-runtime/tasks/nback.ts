/** Position-based Visual N-Back task logic (FR-7). */

export interface NBackConfig {
  n: number;
  trials: number;
}

export interface NBackStimulus {
  position: number;
  targetType: "position";
  expectedMatch: boolean;
}

/** A random source matching `Math.random`'s `[0, 1)` contract. */
export type Rng = () => number;

const MIN_N = 1;
const MAX_N = 3;
const MIN_TRIALS = 1;
const MAX_TRIALS = 60;
const BOARD_CELLS = 9;
const MATCH_RATE = 0.3;

/** Clamp external task configuration to a playable visual N-Back session. */
export function normalizeNBackConfig(config: NBackConfig): NBackConfig {
  return {
    n: clampInteger(config.n, MIN_N, MAX_N, MIN_N),
    trials: clampInteger(config.trials, MIN_TRIALS, MAX_TRIALS, MIN_TRIALS),
  };
}

/** True when a position repeats the position exactly n trials earlier. */
export function isNBackMatch(positions: readonly number[], index: number, n: number): boolean {
  return index >= n && positions[index] === positions[index - n];
}

/**
 * Generate a balanced-enough position sequence. Matches are explicitly
 * introduced after the warm-up period so the exercise does not rely on the
 * low chance of a random repeat in a nine-cell board.
 */
export function buildNBackSequence(config: NBackConfig, rng: Rng = Math.random): NBackStimulus[] {
  const normalized = normalizeNBackConfig(config);
  const positions: number[] = [];

  for (let index = 0; index < normalized.trials; index += 1) {
    const shouldMatch = index >= normalized.n && rng() < MATCH_RATE;
    if (shouldMatch) {
      positions.push(positions[index - normalized.n] as number);
      continue;
    }

    let position = Math.floor(rng() * BOARD_CELLS);
    if (index >= normalized.n && position === positions[index - normalized.n]) {
      position = (position + 1) % BOARD_CELLS;
    }
    positions.push(position);
  }

  return positions.map((position, index) => ({
    position,
    targetType: "position",
    expectedMatch: isNBackMatch(positions, index, normalized.n),
  }));
}

function clampInteger(value: number, minimum: number, maximum: number, fallback: number): number {
  if (!Number.isFinite(value)) {
    return fallback;
  }
  return Math.min(maximum, Math.max(minimum, Math.floor(value)));
}
