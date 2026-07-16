import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api, type DailyPlanDto, type SessionDto } from "../../shared/api";
import { useAuthStore } from "../../shared/useAuthStore";
import { useTrainingStore } from "../../shared/useTrainingStore";
import TodayView from "./TodayView.vue";

beforeEach(() => {
  localStorage.clear();
  setActivePinia(createPinia());
});

afterEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
});

function planDto(): DailyPlanDto {
  return {
    id: "plan_1",
    user_id: "u1",
    plan_date: "2026-07-16",
    status: "ready",
    estimated_minutes: 5,
    items: [
      {
        id: "item_1",
        sequence: 1,
        task_slug: "stroop",
        task_version: "1.0.0",
        domain: "attention_control",
        estimated_minutes: 2,
        config: {},
      },
      {
        id: "item_2",
        sequence: 2,
        task_slug: "visual-search",
        task_version: "1.0.0",
        domain: "processing_speed",
        estimated_minutes: 3,
        config: {},
      },
    ],
  };
}

function resumableSession(): SessionDto {
  return {
    id: "session_1",
    daily_plan_id: "plan_1",
    status: "interrupted",
    started_at: "2026-07-16T08:00:00Z",
    completed_at: null,
    task_runs: [],
  };
}

describe("TodayView task selection", () => {
  it("shows all 14 tasks with the current plan preselected as today's recommendation", () => {
    const store = useTrainingStore();
    const wrapper = mount(TodayView);

    const controls = wrapper.findAll('[data-testid="task-selector"]');

    expect(controls).toHaveLength(14);
    expect(controls.filter((control) => (control.element as HTMLInputElement).checked)).toHaveLength(
      store.plan.items.length,
    );
    expect(wrapper.text()).toContain("今日推荐");
    expect(wrapper.text()).toContain("实验");
  });

  it("disables an empty guest selection and applies the selected subset before starting", async () => {
    const store = useTrainingStore();
    const selectPlanTasks = vi.spyOn(store, "selectPlanTasks");
    const wrapper = mount(TodayView);
    const controls = wrapper.findAll('[data-testid="task-selector"]');

    for (const control of controls.filter((control) => (control.element as HTMLInputElement).checked)) {
      await control.setValue(false);
    }
    expect(wrapper.get('[data-testid="start-training"]').attributes("disabled")).toBeDefined();

    await controls[0]!.setValue(true);
    await controls[1]!.setValue(true);
    await wrapper.get('[data-testid="start-training"]').trigger("click");

    expect(selectPlanTasks).toHaveBeenCalledWith(["visual-n-back", "stroop"]);
    expect(wrapper.emitted("start")).toHaveLength(1);
  });

  it("uses light-mode item durations for the guest selection total", () => {
    const store = useTrainingStore();
    store.setLightMode(true);
    const wrapper = mount(TodayView);

    expect(wrapper.findAll(".summary-band .metric-value")[0]!.text()).toBe(
      String(store.plan.estimatedMinutes),
    );
  });

  it("replaces an authenticated plan through the API before emitting start", async () => {
    vi.spyOn(api, "todayPlan").mockResolvedValue(planDto());
    vi.spyOn(api, "resumableSession").mockResolvedValue(null);
    const selectedPlan = { ...planDto(), estimated_minutes: 2, items: [planDto().items[0]!] };
    const updatePlanSelection = vi.spyOn(api, "updateTodayPlanSelection").mockResolvedValue(selectedPlan);
    useAuthStore().token = "token";

    const wrapper = mount(TodayView);
    await vi.waitFor(() => expect(wrapper.findAll('[data-testid="task-selector"]')).toHaveLength(14));
    for (const control of wrapper.findAll('[data-testid="task-selector"]')) {
      if ((control.element as HTMLInputElement).checked) {
        await control.setValue(false);
      }
    }
    await wrapper.findAll('[data-testid="task-selector"]')[1]!.setValue(true);
    await wrapper.get('[data-testid="start-training"]').trigger("click");

    await vi.waitFor(() => expect(wrapper.emitted("start")).toHaveLength(1));
    expect(updatePlanSelection).toHaveBeenCalledWith(["stroop"]);
  });

  it("locks an authenticated resumable plan and continues without replacing it", async () => {
    vi.spyOn(api, "todayPlan").mockResolvedValue(planDto());
    vi.spyOn(api, "resumableSession").mockResolvedValue(resumableSession());
    const updatePlanSelection = vi.spyOn(api, "updateTodayPlanSelection");
    useAuthStore().token = "token";

    const wrapper = mount(TodayView);
    await vi.waitFor(() => expect(wrapper.text()).toContain("继续训练"));

    expect(wrapper.findAll('[data-testid="task-selector"]')).toHaveLength(14);
    expect(wrapper.findAll('[data-testid="task-selector"]').every((control) => control.attributes("disabled") !== undefined)).toBe(true);
    await wrapper.get('[data-testid="start-training"]').trigger("click");

    expect(updatePlanSelection).not.toHaveBeenCalled();
    expect(wrapper.emitted("start")).toHaveLength(1);
  });

  it("locks a completed API plan even without a resumable session", async () => {
    vi.spyOn(api, "todayPlan").mockResolvedValue({ ...planDto(), status: "completed" });
    vi.spyOn(api, "resumableSession").mockResolvedValue(null);
    const updatePlanSelection = vi.spyOn(api, "updateTodayPlanSelection");
    useAuthStore().token = "token";

    const wrapper = mount(TodayView);
    await vi.waitFor(() => expect(wrapper.text()).toContain("今天已完成"));

    const start = wrapper.get('[data-testid="start-training"]');
    expect(start.text()).toBe("今天已完成");
    expect(start.attributes("disabled")).toBeDefined();
    await start.trigger("click");

    expect(updatePlanSelection).not.toHaveBeenCalled();
    expect(wrapper.emitted("start")).toBeUndefined();
  });

  it("disables a completed guest plan and never starts it again", async () => {
    const store = useTrainingStore();
    store.plan.items.forEach((item) => store.completeTask(item.taskSlug));
    const selectPlanTasks = vi.spyOn(store, "selectPlanTasks");
    const wrapper = mount(TodayView);

    const start = wrapper.get('[data-testid="start-training"]');
    expect(start.text()).toBe("今天已完成");
    expect(start.attributes("disabled")).toBeDefined();
    await start.trigger("click");

    expect(selectPlanTasks).not.toHaveBeenCalled();
    expect(wrapper.emitted("start")).toBeUndefined();
  });
});
