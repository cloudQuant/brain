import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { useTrainingStore } from "../../shared/useTrainingStore";
import type { TrialRecord } from "../../task-runtime/types";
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

/** Emit a normal, scored completion from the currently mounted task component. */
async function completeCurrent(wrapper: ReturnType<typeof mountSession>) {
  const taskNames = [
    "NBackTask",
    "StroopTask",
    "SchulteTask",
    "VisualSearchTask",
    "DelayedRecallTask",
  ];
  const trial: TrialRecord = {
    trialIndex: 1,
    stimulus: {},
    response: {},
    correct: true,
    reactionMs: 100,
  };
  for (const name of taskNames) {
    const task = wrapper.findComponent({ name });
    if (task.exists()) {
      task.vm.$emit("trial", trial);
      task.vm.$emit("complete", [trial]);
      await wrapper.vm.$nextTick();
      return;
    }
  }
  throw new Error("no completable task control found");
}

describe("SessionView task-advancing state machine", () => {
  it("mounts the first plan task (Visual N-Back) on enter", () => {
    const wrapper = mountSession();

    expect(wrapper.find('[data-testid="training-panel"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="nback-task"]').exists()).toBe(true);
  });

  it("advances to the next task when the current one completes", async () => {
    const wrapper = mountSession();

    // Task 1 (Visual N-Back) -> complete -> task 2 (Stroop) mounts.
    await completeCurrent(wrapper);

    expect(wrapper.find('[data-testid="stroop-task"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="nback-task"]').exists()).toBe(false);
  });

  it("pauses without recording completion when the current task is ended early", async () => {
    const store = useTrainingStore();
    const wrapper = mountSession();

    await wrapper.get('[data-testid="nback-end-early"]').trigger("click");

    expect(wrapper.emitted("pause")).toHaveLength(1);
    expect(store.completedTaskSlugs).toEqual([]);
    expect(store.taskScoreHistory).toEqual([]);
    expect(wrapper.find('[data-testid="stroop-task"]').exists()).toBe(false);
  });

  it("finishes after a selected two-task subset without entering other tasks", async () => {
    const store = useTrainingStore();
    store.selectPlanTasks(["visual-n-back", "stroop"]);
    const wrapper = mountSession();

    await completeCurrent(wrapper);
    expect(wrapper.find('[data-testid="stroop-task"]').exists()).toBe(true);

    await completeCurrent(wrapper);
    expect(wrapper.find('[data-testid="session-complete"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="visual-search-task"]').exists()).toBe(false);
    expect(store.completedTaskSlugs).toEqual(["visual-n-back", "stroop"]);
  });

  it("shows the complete panel and increments completedSessions only after the full plan", async () => {
    const store = useTrainingStore();
    const coreTaskSlugs = ["visual-n-back", "stroop", "schulte-table", "visual-search", "delayed-recall"];
    store.selectPlanTasks(coreTaskSlugs);

    const wrapper = mountSession();

    // Complete all tasks except the last one
    for (let i = 0; i < coreTaskSlugs.length - 1; i += 1) {
      await completeCurrent(wrapper);
    }
    expect(store.completedSessions).toBe(0);
    expect(store.plan.status).toBe("ready");

    await completeCurrent(wrapper); // Last task

    expect(store.completedSessions).toBe(1);
    expect(store.plan.status).toBe("completed");
    expect(wrapper.find('[data-testid="session-complete"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="training-panel"]').exists()).toBe(false);
  });

  it("remounts each task fresh via the plan-item key (no stale trial state)", async () => {
    const store = useTrainingStore();
    store.selectPlanTasks([
      "visual-n-back",
      "stroop",
      "schulte-table",
      "visual-search",
      "delayed-recall",
    ]);
    const wrapper = mountSession();

    // Walk through all tasks; each mount must start with zero recorded trials.
    const taskSequence = ["stroop-task", "schulte-task", "visual-search-task", "delayed-recall-task"];
    for (const expected of taskSequence) {
      await completeCurrent(wrapper);
      // The newly mounted task panel should not carry a score row yet.
      expect(wrapper.find('[data-testid="task-score"]').exists()).toBe(false);
      expect(wrapper.find(`[data-testid="${expected}"]`).exists()).toBe(true);
    }
  });
});
