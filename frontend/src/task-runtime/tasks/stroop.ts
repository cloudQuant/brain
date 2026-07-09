/**
 * Stroop task logic (FR-8).
 *
 * The Stroop effect: a color word (e.g. the word "红") is rendered in an ink
 * color that may differ from the word's meaning. The user responds to the INK
 * color, not the word, training inhibitory control. Both congruent and
 * incongruent trials are recorded.
 *
 * Pure logic only — no Vue, no DOM. The component layer renders the stimulus
 * and collects responses; this module decides what to show and what is correct.
 *
 * Accessibility (NFR-3): color is never the sole information channel. Every
 * color also carries a distinct symbol, so a color-blind user can play via the
 * symbol overlay when `colorBlindMode` is enabled in the component.
 */

export interface StroopColor {
  /** Stable machine key, e.g. "red". */
  key: string;
  /** Localized word shown as the semantic stimulus. */
  label: string;
  /** Distinct glyph rendered as a non-color fallback (NFR-3). */
  symbol: string;
}

export const STROOP_COLORS: readonly StroopColor[] = [
  { key: "red", label: "红", symbol: "▲" },
  { key: "green", label: "绿", symbol: "●" },
  { key: "blue", label: "蓝", symbol: "■" },
  { key: "yellow", label: "黄", symbol: "◆" },
] as const;

export type StroopColorKey = (typeof STROOP_COLORS)[number]["key"];

export interface StroopStimulus {
  /** The color word displayed as text (its meaning). */
  wordColorKey: StroopColorKey;
  /** The ink color used to render the word. */
  inkColorKey: StroopColorKey;
  /** True when the word meaning matches the ink color. */
  isCongruent: boolean;
  /** The correct response: the ink color key. */
  correctResponseKey: StroopColorKey;
}

export interface StroopConfig {
  trials: number;
  colorBlindMode?: boolean;
}

/** A random source matching `Math.random`'s `[0, 1)` contract. */
export type Rng = () => number;

const DEFAULT_RNG: Rng = Math.random;

function pick<T>(items: readonly T[], rng: Rng): T {
  return items[Math.floor(rng() * items.length)] as T;
}

function colorByKey(key: string): StroopColor {
  const found = STROOP_COLORS.find((color) => color.key === key);
  if (!found) {
    throw new Error(`unknown stroop color key: ${key}`);
  }
  return found;
}

/**
 * Generate one Stroop trial. Congruency is decided first so both congruent and
 * incongruent trials occur; the word and ink are then sampled consistently.
 */
export function generateStroopTrial(rng: Rng = DEFAULT_RNG): StroopStimulus {
  const ink = pick(STROOP_COLORS, rng);
  const congruent = rng() < 0.4;
  const word = congruent ? ink : pickOther(STROOP_COLORS, ink, rng);

  return {
    wordColorKey: word.key,
    inkColorKey: ink.key,
    isCongruent: word.key === ink.key,
    correctResponseKey: ink.key,
  };
}

function pickOther<T>(items: readonly T[], exclude: T, rng: Rng): T {
  const others = items.filter((item) => item !== exclude);
  return pick(others, rng);
}

/** True when the user's response matches the stimulus ink color. */
export function scoreStroopResponse(stimulus: StroopStimulus, responseKey: string): boolean {
  return stimulus.correctResponseKey === responseKey;
}

/** Build the response option set, stable order for keyboard mapping (1-4). */
export function stroopResponseOptions(): readonly StroopColor[] {
  return STROOP_COLORS;
}

/** Human label for a color key (used by the component for aria labels). */
export function stroopLabel(key: string): string {
  return colorByKey(key).label;
}

/** Symbol fallback for a color key (NFR-3 color-blind mode). */
export function stroopSymbol(key: string): string {
  return colorByKey(key).symbol;
}
