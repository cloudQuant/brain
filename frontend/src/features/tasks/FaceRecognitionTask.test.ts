import { mount } from "@vue/test-utils";
import { afterEach, describe, expect, it, vi } from "vitest";

import FaceRecognitionTask from "./FaceRecognitionTask.vue";

describe("FaceRecognitionTask", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("renders the task container with correct testid", () => {
    const wrapper = mount(FaceRecognitionTask, {
      props: { config: {'studyCount': 4, 'studyMs': 3000, 'testTrials': 10} },
    });
    expect(wrapper.find('[data-testid="face-recognition"]').exists()).toBe(true);
  });

  it("accepts config prop with difficulty parameters", () => {
    const wrapper = mount(FaceRecognitionTask, {
      props: { config: {'studyCount': 4, 'studyMs': 3000, 'testTrials': 10} },
    });
    expect(wrapper.props("config")).toEqual({'studyCount': 4, 'studyMs': 3000, 'testTrials': 10});
  });

  it("renders without errors when no config provided", () => {
    const wrapper = mount(FaceRecognitionTask);
    expect(wrapper.vm).toBeDefined();
  });

  it("emits a scored trial and completes a one-trial protocol", async () => {
    vi.useFakeTimers();
    vi.spyOn(Math, "random").mockReturnValue(0.1);
    const wrapper = mount(FaceRecognitionTask, {
      props: { config: { studyCount: 4, studyMs: 1, testTrials: 1 } },
    });

    await vi.advanceTimersByTimeAsync(1);
    await wrapper.get('[data-testid="face-same"]').trigger("click");

    expect(wrapper.emitted("trial")).toHaveLength(1);
    await vi.advanceTimersByTimeAsync(1200);
    expect(wrapper.emitted("complete")).toHaveLength(1);
  });
});
