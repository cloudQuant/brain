import {
  buildNBackSequence,
  isNBackMatch,
  normalizeNBackConfig,
  type Rng,
} from "./nback";

function sequenceRng(values: number[]): Rng {
  let index = 0;
  return () => {
    const value = values[index % values.length] as number;
    index += 1;
    return value;
  };
}

describe("nback", () => {
  it("normalizes only supported n and trial ranges", () => {
    expect(normalizeNBackConfig({ n: 2, trials: 12 })).toEqual({ n: 2, trials: 12 });
    expect(normalizeNBackConfig({ n: 0, trials: 1 })).toEqual({ n: 1, trials: 1 });
    expect(normalizeNBackConfig({ n: 9, trials: 99 })).toEqual({ n: 3, trials: 60 });
  });

  it("marks a position match only after n prior trials", () => {
    const positions = [0, 3, 0, 4];

    expect(isNBackMatch(positions, 0, 2)).toBe(false);
    expect(isNBackMatch(positions, 1, 2)).toBe(false);
    expect(isNBackMatch(positions, 2, 2)).toBe(true);
    expect(isNBackMatch(positions, 3, 2)).toBe(false);
  });

  it("builds a valid sequence whose expected matches agree with its positions", () => {
    const sequence = buildNBackSequence(
      { n: 2, trials: 8 },
      sequenceRng([0.1, 0.8, 0.2, 0.1, 0.7, 0.6, 0.1, 0.4, 0.3, 0.9]),
    );

    expect(sequence).toHaveLength(8);
    expect(sequence.every((trial) => trial.position >= 0 && trial.position < 9)).toBe(true);
    for (const [index, trial] of sequence.entries()) {
      expect(trial.expectedMatch).toBe(
        isNBackMatch(
          sequence.map((item) => item.position),
          index,
          2,
        ),
      );
    }
  });
});
