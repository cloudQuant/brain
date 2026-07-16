import { mount } from "@vue/test-utils";
import { afterEach, describe, expect, it, vi } from "vitest";

import DigitSpanTask from "./DigitSpanTask.vue";

describe("DigitSpanTask", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("renders the task container with correct testid", () => {
    const wrapper = mount(DigitSpanTask, {
      props: { config: {'startLength': 3, 'maxRounds': 3, 'encodingMs': 2000} },
    });
    expect(wrapper.find('[data-testid="digit-span-task"]').exists()).toBe(true);
  });

  it("accepts config prop with difficulty parameters", () => {
    const wrapper = mount(DigitSpanTask, {
      props: { config: {'startLength': 3, 'maxRounds': 3, 'encodingMs': 2000} },
    });
    expect(wrapper.props("config")).toEqual({'startLength': 3, 'maxRounds': 3, 'encodingMs': 2000});
  });

  it("renders without errors when no config provided", () => {
    const wrapper = mount(DigitSpanTask);
    expect(wrapper.vm).toBeDefined();
  });

  it("emits a scored trial and completes a one-round protocol", async () => {
    vi.useFakeTimers();
    vi.spyOn(Math, "random").mockReturnValue(0.1);
    const wrapper = mount(DigitSpanTask, {
      props: { config: { startLength: 3, maxRounds: 1, encodingMs: 1500 } },
    });

    await vi.advanceTimersByTimeAsync(1500);
    await wrapper.get('[data-testid="digit-input"]').setValue("111");
    await wrapper.get('[data-testid="digit-submit"]').trigger("click");

    expect(wrapper.emitted("trial")).toHaveLength(1);
    await vi.advanceTimersByTimeAsync(1200);
    expect(wrapper.emitted("complete")).toHaveLength(1);
  });
});
