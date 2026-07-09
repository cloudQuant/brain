import {
  generateStroopTrial,
  scoreStroopResponse,
  STROOP_COLORS,
  stroopLabel,
  stroopResponseOptions,
  stroopSymbol,
} from "./stroop";
import type { Rng, StroopStimulus } from "./stroop";

/** Deterministic RNG for tests: cycles through a fixed sequence. */
function sequenceRng(values: number[]): Rng {
  let index = 0;
  return () => {
    const value = values[index % values.length] as number;
    index += 1;
    return value;
  };
}

function isValidKey(key: string): boolean {
  return STROOP_COLORS.some((color) => color.key === key);
}

describe("stroop", () => {
  describe("generateStroopTrial", () => {
    it("always sets correctResponseKey to the ink color", () => {
      const rng = sequenceRng([0.1, 0.6, 0.9, 0.3, 0.5]);
      for (let i = 0; i < 20; i += 1) {
        const trial = generateStroopTrial(rng);
        expect(trial.correctResponseKey).toBe(trial.inkColorKey);
      }
    });

    it("produces valid color keys only", () => {
      const rng = sequenceRng([0.05, 0.55, 0.2, 0.8, 0.4, 0.95, 0.15, 0.7]);
      for (let i = 0; i < 20; i += 1) {
        const trial = generateStroopTrial(rng);
        expect(isValidKey(trial.wordColorKey)).toBe(true);
        expect(isValidKey(trial.inkColorKey)).toBe(true);
      }
    });

    it("marks isCongruent true only when word and ink match", () => {
      const rng = sequenceRng([0.1, 0.6, 0.9, 0.3, 0.5, 0.05, 0.2, 0.8, 0.45, 0.15]);
      const trials: StroopStimulus[] = Array.from({ length: 12 }, () => generateStroopTrial(rng));
      for (const trial of trials) {
        expect(trial.isCongruent).toBe(trial.wordColorKey === trial.inkColorKey);
      }
    });

    it("can produce a congruent trial", () => {
      // call A picks ink (0.5 -> blue); call B decides congruency (0.1 < 0.4 -> true)
      const trial = generateStroopTrial(sequenceRng([0.5, 0.1]));
      expect(trial.isCongruent).toBe(true);
      expect(trial.wordColorKey).toBe(trial.inkColorKey);
    });

    it("can produce an incongruent trial", () => {
      // call A picks ink (0.5 -> blue); call B 0.6 >= 0.4 -> incongruent;
      // call C picks a different word (0.1 -> red)
      const trial = generateStroopTrial(sequenceRng([0.5, 0.6, 0.1]));
      expect(trial.isCongruent).toBe(false);
      expect(trial.wordColorKey).not.toBe(trial.inkColorKey);
    });
  });

  describe("scoreStroopResponse", () => {
    const stimulus: StroopStimulus = {
      wordColorKey: "red",
      inkColorKey: "blue",
      isCongruent: false,
      correctResponseKey: "blue",
    };

    it("returns true when the response matches the ink color", () => {
      expect(scoreStroopResponse(stimulus, "blue")).toBe(true);
    });

    it("returns false when the response differs from the ink color", () => {
      expect(scoreStroopResponse(stimulus, "red")).toBe(false);
      expect(scoreStroopResponse(stimulus, "green")).toBe(false);
    });
  });

  describe("response options and labels", () => {
    it("exposes all four colors in a stable order", () => {
      const options = stroopResponseOptions();
      expect(options.map((o) => o.key)).toEqual(["red", "green", "blue", "yellow"]);
    });

    it("resolves labels and symbols for valid keys", () => {
      expect(stroopLabel("red")).toBe("红");
      expect(stroopSymbol("red")).toBe("▲");
    });

    it("throws on an unknown color key", () => {
      expect(() => stroopLabel("purple")).toThrow(/unknown stroop color key/);
    });
  });
});
