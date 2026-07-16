import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import MonthlyTrainingCalendar from "./MonthlyTrainingCalendar.vue";

describe("MonthlyTrainingCalendar", () => {
  it("renders month navigation, weekday headings, blank cells, and completion counts", async () => {
    const wrapper = mount(MonthlyTrainingCalendar, {
      props: {
        month: "2024-02",
        days: [
          {
            date: "2024-02-29",
            completed_task_slugs: ["stroop", "visual-search"],
            completed_count: 2,
          },
        ],
      },
    });

    expect(wrapper.get('[data-testid="monthly-training-calendar"]')).toBeTruthy();
    expect(wrapper.get('[data-testid="calendar-weekday-mon"]').text()).toBe("一");
    expect(wrapper.findAll('[data-testid^="calendar-empty-"]')).toHaveLength(6);
    expect(wrapper.get('[data-testid="calendar-day-2024-02-29"]').text()).toContain("完成 2 项");

    await wrapper.get('[data-testid="calendar-previous-month"]').trigger("click");
    await wrapper.get('[data-testid="calendar-next-month"]').trigger("click");

    expect(wrapper.emitted("previous-month")).toHaveLength(1);
    expect(wrapper.emitted("next-month")).toHaveLength(1);
  });

  it("shows selected-day task names and an empty state", async () => {
    const wrapper = mount(MonthlyTrainingCalendar, {
      props: {
        month: "2024-02",
        days: [
          {
            date: "2024-02-29",
            completed_task_slugs: ["stroop", "visual-search"],
            completed_count: 2,
          },
        ],
      },
    });

    await wrapper.get('[data-testid="calendar-day-2024-02-29"]').trigger("click");
    expect(wrapper.get('[data-testid="calendar-selected-day"]').text()).toContain("Stroop");
    expect(wrapper.get('[data-testid="calendar-selected-day"]').text()).toContain("Visual Search");

    await wrapper.get('[data-testid="calendar-day-2024-02-28"]').trigger("click");
    expect(wrapper.get('[data-testid="calendar-selected-day-empty"]').text()).toContain("当天没有完成训练");
  });
});
