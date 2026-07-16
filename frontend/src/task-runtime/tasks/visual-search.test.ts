import {
  buildVisualSearchTrial,
  normalizeVisualSearchConfig,
  type Rng,
} from "./visual-search";

function sequenceRng(values: number[]): Rng {
  let index = 0;
  return () => {
    const value = values[index % values.length] as number;
    index += 1;
    return value;
  };
}

describe("visual-search", () => {
  it("normalizes an external configuration to a playable board", () => {
    expect(normalizeVisualSearchConfig({ displayMs: 700, distractors: 4 })).toEqual({
      displayMs: 700,
      distractors: 4,
      trials: 8,
    });
    expect(normalizeVisualSearchConfig({ displayMs: 10, distractors: 99, trials: 0 })).toEqual({
      displayMs: 400,
      distractors: 11,
      trials: 1,
    });
  });

  it("puts exactly one target among the configured number of distractors", () => {
    const trial = buildVisualSearchTrial(4, sequenceRng([0.6]));

    expect(trial.cells).toHaveLength(5);
    expect(trial.cells.filter((cell) => cell === trial.targetSymbol)).toHaveLength(1);
    expect(trial.cells[trial.targetIndex]).toBe(trial.targetSymbol);
    expect(trial.cells.filter((cell) => cell === trial.distractorSymbol)).toHaveLength(4);
  });

  it("samples a target position that remains inside the rendered board", () => {
    const trial = buildVisualSearchTrial(8, sequenceRng([0.99]));

    expect(trial.targetIndex).toBe(8);
    expect(trial.targetIndex).toBeLessThan(trial.cells.length);
  });
});
