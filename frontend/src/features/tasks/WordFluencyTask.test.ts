import { mount } from "@vue/test-utils";
import { afterEach, describe, expect, it, vi } from "vitest";

import WordFluencyTask from "./WordFluencyTask.vue";

describe("WordFluencyTask", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("renders the task container with correct testid", () => {
    const wrapper = mount(WordFluencyTask, {
      props: { config: {'timeLimit': 30, 'minWords': 3, 'rounds': 5} },
    });
    expect(wrapper.find('[data-testid="word-fluency"]').exists()).toBe(true);
  });

  it("accepts config prop with difficulty parameters", () => {
    const wrapper = mount(WordFluencyTask, {
      props: { config: {'timeLimit': 30, 'minWords': 3, 'rounds': 5} },
    });
    expect(wrapper.props("config")).toEqual({'timeLimit': 30, 'minWords': 3, 'rounds': 5});
  });

  it("renders without errors when no config provided", () => {
    const wrapper = mount(WordFluencyTask);
    expect(wrapper.vm).toBeDefined();
  });

  it("emits a scored trial and completes a one-round protocol", async () => {
    vi.useFakeTimers();
    const wrapper = mount(WordFluencyTask, {
      props: { config: { timeLimit: 1, minWords: 0, rounds: 1 } },
    });
    const submit = wrapper.findAll("button").find((button) => button.text() === "提前提交");

    await submit!.trigger("click");

    expect(wrapper.emitted("trial")).toHaveLength(1);
    await vi.advanceTimersByTimeAsync(1500);
    expect(wrapper.emitted("complete")).toHaveLength(1);
  });
});
