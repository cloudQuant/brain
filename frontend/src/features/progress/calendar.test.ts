import { afterEach, describe, expect, it } from "vitest";

import {
  addMonths,
  aggregateGuestCalendarDays,
  buildMonthGrid,
  currentMonthKey,
} from "./calendar";

const originalTimezone = process.env.TZ;

afterEach(() => {
  if (originalTimezone === undefined) {
    delete process.env.TZ;
  } else {
    process.env.TZ = originalTimezone;
  }
});

describe("calendar helpers", () => {
  it("builds a Monday-first leap-year grid with leading and trailing blanks", () => {
    const grid = buildMonthGrid("2024-02");

    expect(grid).toHaveLength(35);
    expect(grid.slice(0, 3)).toEqual([null, null, null]);
    expect(grid[3]).toMatchObject({ date: "2024-02-01", day: 1 });
    expect(grid[31]).toMatchObject({ date: "2024-02-29", day: 29 });
    expect(grid.slice(32)).toEqual([null, null, null]);
  });

  it("moves month keys across year boundaries and derives the current local month", () => {
    expect(addMonths("2025-01", -1)).toBe("2024-12");
    expect(addMonths("2024-12", 1)).toBe("2025-01");
    expect(currentMonthKey(new Date(2024, 1, 29, 23, 30))).toBe("2024-02");
  });

  it("groups explicit UTC timestamps by the browser-local day in a non-UTC timezone", () => {
    process.env.TZ = "America/Los_Angeles";
    const utcMarchButLocalFebruary = "2024-03-01T07:30:00.000Z";
    const utcAndLocalMarch = "2024-03-01T08:15:00.000Z";

    expect(utcMarchButLocalFebruary.slice(0, 10)).toBe("2024-03-01");
    expect(new Date(utcMarchButLocalFebruary).getMonth()).toBe(1);
    expect(new Date(utcMarchButLocalFebruary).getDate()).toBe(29);

    expect(
      aggregateGuestCalendarDays(
        [
          { id: "1", taskSlug: "stroop", completedAt: utcMarchButLocalFebruary, correctCount: 1, totalCount: 1, accuracy: 1, medianReactionMs: null },
          { id: "2", taskSlug: "stroop", completedAt: utcMarchButLocalFebruary, correctCount: 1, totalCount: 1, accuracy: 1, medianReactionMs: null },
          { id: "3", taskSlug: "visual-n-back", completedAt: utcAndLocalMarch, correctCount: 1, totalCount: 1, accuracy: 1, medianReactionMs: null },
        ],
        "2024-02",
      ),
    ).toEqual([
      {
        date: "2024-02-29",
        completed_task_slugs: ["stroop"],
        completed_count: 1,
      },
    ]);
  });

  it("sorts deduplicated task slugs for deterministic output", () => {
    const completedAt = "2024-02-15T12:00:00.000Z";

    const [day] = aggregateGuestCalendarDays(
      [
        { id: "1", taskSlug: "visual-search", completedAt, correctCount: 1, totalCount: 1, accuracy: 1, medianReactionMs: null },
        { id: "2", taskSlug: "stroop", completedAt, correctCount: 1, totalCount: 1, accuracy: 1, medianReactionMs: null },
        { id: "3", taskSlug: "delayed-recall", completedAt, correctCount: 1, totalCount: 1, accuracy: 1, medianReactionMs: null },
      ],
      "2024-02",
    );

    expect(day?.completed_task_slugs).toEqual([
      "delayed-recall",
      "stroop",
      "visual-search",
    ]);
  });
});
