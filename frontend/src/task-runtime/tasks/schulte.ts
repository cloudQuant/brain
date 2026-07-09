/**
 * Schulte Table task logic (FR-9).
 *
 * A grid of shuffled numbers; the user clicks them in ascending order. Records
 * click order, errors (wrong clicks), and completion time. Pure logic only —
 * the component renders the grid and translates clicks into these calls.
 */

export interface SchulteConfig {
  gridSize: number;
}

/** A random source matching `Math.random`'s `[0, 1)` contract. */
export type Rng = () => number;

const DEFAULT_RNG: Rng = Math.random;

export const MIN_GRID_SIZE = 3;
export const MAX_GRID_SIZE = 5;

/** Validate grid size against the supported Schulte range (3x3..5x5). */
export function normalizeGridSize(size: number): number {
  if (!Number.isInteger(size) || size < MIN_GRID_SIZE || size > MAX_GRID_SIZE) {
    throw new Error(`schulte gridSize must be an integer in [${MIN_GRID_SIZE}, ${MAX_GRID_SIZE}]`);
  }
  return size;
}

/**
 * Build a row-major grid of shuffled numbers 1..size². Each number appears
 * exactly once. Returns the values in cell order (index 0 = top-left).
 */
export function buildSchulteGrid(size: number, rng: Rng = DEFAULT_RNG): number[] {
  normalizeGridSize(size);
  const total = size * size;
  const numbers = Array.from({ length: total }, (_, index) => index + 1);

  // Fisher–Yates shuffle producing a new array (no mutation of input).
  const shuffled = [...numbers];
  for (let i = shuffled.length - 1; i > 0; i -= 1) {
    const j = Math.floor(rng() * (i + 1));
    [shuffled[i], shuffled[j]] = [shuffled[j] as number, shuffled[i] as number];
  }
  return shuffled;
}

/** The next number the user must click, starting at 1. */
export function nextExpected(alreadyCorrect: number): number {
  return alreadyCorrect + 1;
}

/**
 * Decide whether clicking `cellIndex` is the correct next move.
 * Returns true when the cell holds the next expected number.
 */
export function isCorrectClick(grid: number[], cellIndex: number, alreadyCorrect: number): boolean {
  const cellValue = grid[cellIndex];
  if (cellValue === undefined) {
    return false;
  }
  return cellValue === nextExpected(alreadyCorrect);
}

/** The number the user must reach to finish the grid. */
export function targetCount(size: number): number {
  return normalizeGridSize(size) ** 2;
}

/** True when every number has been clicked in order. */
export function isComplete(alreadyCorrect: number, size: number): boolean {
  return alreadyCorrect >= targetCount(size);
}
