import { mount } from "@vue/test-utils";
import { afterEach, describe, expect, it, vi } from "vitest";

import MindfulBreathingTask from "./MindfulBreathingTask.vue";

describe("MindfulBreathingTask", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("renders the task container with correct testid", () => {
    const wrapper = mount(MindfulBreathingTask, {
      props: { config: {'guidedCycles': 6, 'freeSeconds': 60} },
    });
    expect(wrapper.find('[data-testid="mindful-breathing"]').exists()).toBe(true);
  });

  it("accepts config prop with difficulty parameters", () => {
    const wrapper = mount(MindfulBreathingTask, {
      props: { config: {'guidedCycles': 6, 'freeSeconds': 60} },
    });
    expect(wrapper.props("config")).toEqual({'guidedCycles': 6, 'freeSeconds': 60});
  });

  it("renders without errors when no config provided", () => {
    const wrapper = mount(MindfulBreathingTask);
    expect(wrapper.vm).toBeDefined();
  });

  it("emits both breathing trials and completes through reflection", async () => {
    vi.useFakeTimers();
    const wrapper = mount(MindfulBreathingTask, {
      props: { config: { guidedCycles: 1, freeSeconds: 1 } },
    });

    await vi.advanceTimersByTimeAsync(21_000);
    await vi.advanceTimersByTimeAsync(1_000);
    await wrapper.get('[data-testid="breathing-submit"]').trigger("click");
    await vi.advanceTimersByTimeAsync(1_000);
    await wrapper.get('[data-testid="breathing-submit"]').trigger("click");

    expect(wrapper.emitted("trial")).toHaveLength(2);
    expect(wrapper.emitted("complete")).toHaveLength(1);
  });
});
