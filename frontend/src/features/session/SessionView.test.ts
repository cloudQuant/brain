import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { useTrainingStore } from "../../shared/useTrainingStore";
import SessionView from "./SessionView.vue";

beforeEach(() => {
  localStorage.clear();
  setActivePinia(createPinia());
});

afterEach(() => {
  localStorage.clear();
});

function mountSession() {
  return mount(SessionView);
}

/** Complete whatever task is currently mounted via its escape/skip control. */
async function completeCurrent(wrapper: ReturnType<typeof mountSession>) {
  const placeholder = wrapper.find('[data-testid="placeholder-complete"]');
  if (placeholder.exists()) {
    await placeholder.trigger("click");
    return;
  }
  const stroopEnd = wrapper.find('[data-testid="stroop-end-early"]');
  if (stroopEnd.exists()) {
    await stroopEnd.trigger("click");
    return;
  }
  const schulteEnd = wrapper.find('[data-testid="schulte-end-early"]');
  if (schulteEnd.exists()) {
    await schulteEnd.trigger("click");
    return;
  }
  throw new Error("no completable task control found");
}

describe("SessionView task-advancing state machine", () => {
  it("mounts the first plan task (visual-n-back placeholder) on enter", () => {
    const wrapper = mountSession();

    expect(wrapper.find('[data-testid="training-panel"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="placeholder-task"]').exists()).toBe(true);
  });

  it("advances to the next task when the current one completes", async () => {
    const wrapper = mountSession();

    // Task 1 (visual-n-back placeholder) -> complete -> task 2 (Stroop) mounts.
    await completeCurrent(wrapper);

    expect(wrapper.find('[data-testid="stroop-task"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="placeholder-task"]').exists()).toBe(false);
  });

  it("shows the complete panel and increments completedSessions only after the full plan", async () => {
    const store = useTrainingStore();
    const wrapper = mountSession();

    for (let i = 0; i < 4; i += 1) {
      await completeCurrent(wrapper);
    }
    expect(store.completedSessions).toBe(0);
    expect(store.plan.status).toBe("ready");

    await completeCurrent(wrapper); // 5th and final task

    expect(store.completedSessions).toBe(1);
    expect(store.plan.status).toBe("completed");
    expect(wrapper.find('[data-testid="session-complete"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="training-panel"]').exists()).toBe(false);
  });

  it("remounts each task fresh via the plan-item key (no stale trial state)", async () => {
    const wrapper = mountSession();

    // Walk through all tasks; each mount must start with zero recorded trials.
    const taskSequence = ["stroop-task", "schulte-task", "placeholder-task", "placeholder-task"];
    for (const expected of taskSequence) {
      await completeCurrent(wrapper);
      // The newly mounted task panel should not carry a score row yet.
      expect(wrapper.find('[data-testid="task-score"]').exists()).toBe(false);
      expect(wrapper.find(`[data-testid="${expected}"]`).exists()).toBe(true);
    }
  });
});
