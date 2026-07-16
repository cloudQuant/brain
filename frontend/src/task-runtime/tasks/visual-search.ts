/** Visual target-search task logic (FR-10). */

export interface VisualSearchConfig {
  displayMs: number;
  distractors: number;
  trials?: number;
}

export interface NormalizedVisualSearchConfig {
  displayMs: number;
  distractors: number;
  trials: number;
}

export interface VisualSearchStimulus {
  targetSymbol: string;
  distractorSymbol: string;
  targetIndex: number;
  cells: string[];
}

/** A random source matching `Math.random`'s `[0, 1)` contract. */
export type Rng = () => number;

const TARGET_SYMBOL = "△";
const DISTRACTOR_SYMBOL = "○";
const DEFAULT_TRIALS = 8;
const MIN_DISPLAY_MS = 400;
const MAX_DISPLAY_MS = 5_000;
const MIN_DISTRACTORS = 2;
const MAX_DISTRACTORS = 11;
const MIN_TRIALS = 1;
const MAX_TRIALS = 30;

/** Clamp plan settings to an accessible, compact target-search board. */
export function normalizeVisualSearchConfig(config: VisualSearchConfig): NormalizedVisualSearchConfig {
  return {
    displayMs: clampInteger(config.displayMs, MIN_DISPLAY_MS, MAX_DISPLAY_MS, MIN_DISPLAY_MS),
    distractors: clampInteger(config.distractors, MIN_DISTRACTORS, MAX_DISTRACTORS, MIN_DISTRACTORS),
    trials:
      config.trials === undefined
        ? DEFAULT_TRIALS
        : clampInteger(config.trials, MIN_TRIALS, MAX_TRIALS, MIN_TRIALS),
  };
}

/** Build one shape-based visual search stimulus with a single target. */
export function buildVisualSearchTrial(distractors: number, rng: Rng = Math.random): VisualSearchStimulus {
  const count = clampInteger(distractors, MIN_DISTRACTORS, MAX_DISTRACTORS, MIN_DISTRACTORS) + 1;
  const targetIndex = Math.min(count - 1, Math.floor(rng() * count));
  const cells = Array.from({ length: count }, () => DISTRACTOR_SYMBOL);
  cells[targetIndex] = TARGET_SYMBOL;

  return {
    targetSymbol: TARGET_SYMBOL,
    distractorSymbol: DISTRACTOR_SYMBOL,
    targetIndex,
    cells,
  };
}

function clampInteger(value: number, minimum: number, maximum: number, fallback: number): number {
  if (!Number.isFinite(value)) {
    return fallback;
  }
  return Math.min(maximum, Math.max(minimum, Math.floor(value)));
}
