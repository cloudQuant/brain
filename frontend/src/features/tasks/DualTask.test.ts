import { mount } from "@vue/test-utils";
import { afterEach, describe, expect, it, vi } from "vitest";

import DualTask from "./DualTask.vue";

describe("DualTask", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("renders the task container with correct testid", () => {
    const wrapper = mount(DualTask, {
      props: { config: {'walkMin': 0.3, 'walkMax': 0.8, 'targetWindow': 12, 'trials': 10} },
    });
    expect(wrapper.find('[data-testid="dual-task"]').exists()).toBe(true);
  });

  it("accepts config prop with difficulty parameters", () => {
    const wrapper = mount(DualTask, {
      props: { config: {'walkMin': 0.3, 'walkMax': 0.8, 'targetWindow': 12, 'trials': 10} },
    });
    expect(wrapper.props("config")).toEqual({'walkMin': 0.3, 'walkMax': 0.8, 'targetWindow': 12, 'trials': 10});
  });

  it("renders without errors when no config provided", () => {
    const wrapper = mount(DualTask);
    expect(wrapper.vm).toBeDefined();
  });

  it("emits a scored trial and completes a one-trial protocol", async () => {
    vi.useFakeTimers();
    const wrapper = mount(DualTask, {
      props: { config: { walkMin: 0.3, walkMax: 0.8, targetWindow: 12, trials: 1 } },
    });

    await wrapper.get('[data-testid="dual-step"]').trigger("click");

    expect(wrapper.emitted("trial")).toHaveLength(1);
    await vi.advanceTimersByTimeAsync(1000);
    expect(wrapper.emitted("complete")).toHaveLength(1);
  });
});
