import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const apiMocks = vi.hoisted(() => ({
  todayPlan: vi.fn(),
  updateTodayPlanSelection: vi.fn(),
  resumableSession: vi.fn(),
  createSession: vi.fn(),
  interruptSession: vi.fn(),
  createTaskRun: vi.fn(),
  submitTrials: vi.fn(),
  completeTaskRun: vi.fn(),
  completeSession: vi.fn(),
  progress: vi.fn(),
}));

vi.mock("./api", async () => {
  const actual = await vi.importActual<typeof import("./api")>("./api");
  return { ...actual, api: apiMocks };
});

vi.mock("./useAuthStore", () => ({
  useAuthStore: () => ({ isAuthenticated: true }),
}));

import { ApiError, type SessionDto } from "./api";
import { useApiSession } from "./useApiSession";

beforeEach(() => {
  setActivePinia(createPinia());
  vi.clearAllMocks();
});

afterEach(() => {
  vi.clearAllMocks();
});

function planDto(items: Array<{ task_slug: string; task_version: string }>) {
  return {
    id: "plan_1",
    user_id: "u_1",
    plan_date: "2026-07-10",
    status: "ready",
    estimated_minutes: 10,
    items: items.map((item, index) => ({
      id: `item_${index}`,
      sequence: index + 1,
      task_slug: item.task_slug,
      task_version: item.task_version,
      domain: "attention_control",
      estimated_minutes: 2,
      config: {},
    })),
  };
}

function run(slug: string, completed: boolean, trialCount = 0) {
  return {
    id: `run_${slug}`,
    task_slug: slug,
    task_version: "1.0.0",
    started_at: "2026-07-10T09:00:00Z",
    completed_at: completed ? "2026-07-10T09:02:00Z" : null,
    trial_count: trialCount,
  };
}

function sessionDto(runs: ReturnType<typeof run>[]): SessionDto {
  return {
    id: "session_1",
    daily_plan_id: "plan_1",
    status: "active",
    started_at: "2026-07-10T09:00:00Z",
    completed_at: null,
    task_runs: runs,
  };
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
    resolve = resolvePromise;
    reject = rejectPromise;
  });
  return { promise, resolve, reject };
}

describe("useApiSession resume engine (FR-6)", () => {
  it("replaces the API plan with the selected task subset before a session starts", async () => {
    apiMocks.todayPlan.mockResolvedValue(
      planDto([
        { task_slug: "stroop", task_version: "1.0.0" },
        { task_slug: "schulte-table", task_version: "1.0.0" },
        { task_slug: "visual-search", task_version: "1.0.0" },
      ]),
    );
    apiMocks.resumableSession.mockResolvedValue(null);
    const selectedPlan = planDto([
      { task_slug: "stroop", task_version: "1.0.0" },
      { task_slug: "visual-search", task_version: "1.0.0" },
    ]);
    apiMocks.updateTodayPlanSelection.mockResolvedValue(selectedPlan);

    const session = useApiSession();
    await session.loadPlan();
    await session.updatePlanSelection(["stroop", "visual-search"]);

    expect(apiMocks.updateTodayPlanSelection).toHaveBeenCalledWith(["stroop", "visual-search"]);
    expect(session.plan.value).toEqual(selectedPlan);
  });

  it("clears stale session state when a selected plan replaces the current plan", async () => {
    apiMocks.todayPlan.mockResolvedValue(
      planDto([
        { task_slug: "stroop", task_version: "1.0.0" },
        { task_slug: "schulte-table", task_version: "1.0.0" },
      ]),
    );
    apiMocks.resumableSession.mockResolvedValue(null);
    apiMocks.createSession.mockResolvedValue(
      sessionDto([run("stroop", true, 4), run("schulte-table", false, 2)]),
    );
    apiMocks.updateTodayPlanSelection.mockResolvedValue(
      planDto([{ task_slug: "visual-search", task_version: "1.0.0" }]),
    );

    const session = useApiSession();
    await session.loadPlan();
    await session.ensureSession();
    await session.updatePlanSelection(["visual-search"]);

    expect(session.sessionId.value).toBeNull();
    expect(session.sessionReady.value).toBe(false);
    expect(session.completedTaskSlugs.value).toEqual([]);
    expect(session.resumeOffsetFor("schulte-table")).toBe(0);
  });

  it("rehydrates completed tasks and an in-progress run on resume", async () => {
    apiMocks.todayPlan.mockResolvedValue(
      planDto([{ task_slug: "stroop", task_version: "1.0.0" }, { task_slug: "schulte-table", task_version: "1.0.0" }]),
    );
    apiMocks.resumableSession.mockResolvedValue(null);
    // stroop is finished; schulte is mid-task with 3 trials already submitted.
    apiMocks.createSession.mockResolvedValue(
      sessionDto([run("stroop", true, 4), run("schulte-table", false, 3)]),
    );

    const session = useApiSession();
    await session.loadPlan();
    await session.ensureSession();

    expect(session.completedTaskSlugs.value).toEqual(["stroop"]);
    // The in-progress run is reused and its trial count becomes the resume offset.
    expect(session.resumeOffsetFor("schulte-table")).toBe(3);
    expect(session.currentItem.value?.task_slug).toBe("schulte-table"); // skips finished stroop
  });

  it("starts a fresh run when the task has no in-progress run", async () => {
    apiMocks.todayPlan.mockResolvedValue(planDto([{ task_slug: "stroop", task_version: "1.0.0" }]));
    apiMocks.resumableSession.mockResolvedValue(null);
    apiMocks.createSession.mockResolvedValue(sessionDto([]));
    apiMocks.createTaskRun.mockResolvedValue({
      id: "run_new",
      task_slug: "stroop",
      task_version: "1.0.0",
      started_at: "t",
      completed_at: null,
      trial_count: 0,
    });

    const session = useApiSession();
    await session.loadPlan();
    await session.ensureSession();
    await session.startTask("stroop", "1.0.0");

    expect(apiMocks.createTaskRun).toHaveBeenCalledWith("session_1", "stroop", "1.0.0");
    expect(session.resumeOffsetFor("stroop")).toBe(0);
  });

  it("reuses the in-progress run instead of creating a new one", async () => {
    apiMocks.todayPlan.mockResolvedValue(planDto([{ task_slug: "stroop", task_version: "1.0.0" }]));
    apiMocks.resumableSession.mockResolvedValue(null);
    apiMocks.createSession.mockResolvedValue(sessionDto([run("stroop", false, 2)]));

    const session = useApiSession();
    await session.loadPlan();
    await session.ensureSession();
    await session.startTask("stroop", "1.0.0");

    expect(apiMocks.createTaskRun).not.toHaveBeenCalled(); // reused, not re-created
  });

  it("completeTask submits buffered trials then marks the run complete", async () => {
    apiMocks.todayPlan.mockResolvedValue(planDto([{ task_slug: "stroop", task_version: "1.0.0" }]));
    apiMocks.resumableSession.mockResolvedValue(null);
    apiMocks.createSession.mockResolvedValue(sessionDto([]));
    apiMocks.createTaskRun.mockResolvedValue({
      id: "run_new",
      task_slug: "stroop",
      task_version: "1.0.0",
      started_at: "t",
      completed_at: null,
      trial_count: 0,
    });
    apiMocks.submitTrials.mockResolvedValue({ accepted: 1 });
    apiMocks.completeTaskRun.mockResolvedValue({ id: "run_new", task_slug: "stroop", completed_at: "t" });

    const session = useApiSession();
    await session.loadPlan();
    await session.ensureSession();
    await session.startTask("stroop", "1.0.0");
    session.bufferTrial({
      trial_index: 1,
      stimulus: { inkColorKey: "red" },
      response: { responseKey: "red" },
      correct: true,
      reaction_ms: 500,
    });
    await session.completeTask("stroop");

    expect(apiMocks.submitTrials).toHaveBeenCalledWith("session_1", "run_new", [
      expect.objectContaining({ trial_index: 1 }),
    ]);
    expect(apiMocks.completeTaskRun).toHaveBeenCalledWith("session_1", "run_new");
    expect(session.completedTaskSlugs.value).toEqual(["stroop"]);
  });

  it("ignores a duplicate completion callback for an already-completed task", async () => {
    apiMocks.todayPlan.mockResolvedValue(planDto([{ task_slug: "stroop", task_version: "1.0.0" }]));
    apiMocks.resumableSession.mockResolvedValue(null);
    apiMocks.createSession.mockResolvedValue(sessionDto([run("stroop", false, 0)]));
    apiMocks.completeTaskRun.mockResolvedValue({ id: "run_stroop", task_slug: "stroop", completed_at: "t" });

    const session = useApiSession();
    await session.loadPlan();
    await session.ensureSession();
    await session.completeTask("stroop");
    await session.completeTask("stroop");

    expect(apiMocks.completeTaskRun).toHaveBeenCalledTimes(1);
    expect(session.completedTaskSlugs.value).toEqual(["stroop"]);
  });

  it("shares one in-flight completion promise for concurrent callbacks", async () => {
    apiMocks.todayPlan.mockResolvedValue(planDto([{ task_slug: "stroop", task_version: "1.0.0" }]));
    apiMocks.resumableSession.mockResolvedValue(null);
    apiMocks.createSession.mockResolvedValue(sessionDto([run("stroop", false, 0)]));
    const submit = deferred<{ accepted: number }>();
    apiMocks.submitTrials.mockReturnValue(submit.promise);
    apiMocks.completeTaskRun.mockResolvedValue({ id: "run_stroop", task_slug: "stroop", completed_at: "t" });

    const session = useApiSession();
    await session.loadPlan();
    await session.ensureSession();
    session.bufferTrial({
      trial_index: 1,
      stimulus: { inkColorKey: "red" },
      response: { responseKey: "red" },
      correct: true,
      reaction_ms: 500,
    });

    const first = session.completeTask("stroop");
    const second = session.completeTask("stroop");

    expect(second).toBe(first);
    expect(apiMocks.submitTrials).toHaveBeenCalledTimes(1);
    submit.resolve({ accepted: 1 });
    await Promise.all([first, second]);

    expect(apiMocks.completeTaskRun).toHaveBeenCalledTimes(1);
    expect(session.completedTaskSlugs.value).toEqual(["stroop"]);
  });

  it("interruptSession flushes mid-task trials before pausing", async () => {
    apiMocks.todayPlan.mockResolvedValue(planDto([{ task_slug: "stroop", task_version: "1.0.0" }]));
    apiMocks.resumableSession.mockResolvedValue(null);
    apiMocks.createSession.mockResolvedValue(sessionDto([]));
    apiMocks.createTaskRun.mockResolvedValue({
      id: "run_new",
      task_slug: "stroop",
      task_version: "1.0.0",
      started_at: "t",
      completed_at: null,
      trial_count: 0,
    });
    apiMocks.submitTrials.mockResolvedValue({ accepted: 2 });
    apiMocks.interruptSession.mockResolvedValue({} as SessionDto);

    const session = useApiSession();
    await session.loadPlan();
    await session.ensureSession();
    await session.startTask("stroop", "1.0.0");
    session.bufferTrial({
      trial_index: 1,
      stimulus: { inkColorKey: "red" },
      response: { responseKey: "red" },
      correct: true,
      reaction_ms: 500,
    });
    session.bufferTrial({
      trial_index: 2,
      stimulus: { inkColorKey: "blue" },
      response: { responseKey: "blue" },
      correct: true,
      reaction_ms: 600,
    });
    await session.interruptSession();

    // Trials flushed to the backend so resume continues from trial 3.
    expect(apiMocks.submitTrials).toHaveBeenCalledWith("session_1", "run_new", [
      expect.objectContaining({ trial_index: 1 }),
      expect.objectContaining({ trial_index: 2 }),
    ]);
    expect(apiMocks.interruptSession).toHaveBeenCalledWith("session_1");
  });

  it("exposes resumable state from loadResumable for the Today screen", async () => {
    apiMocks.todayPlan.mockResolvedValue(planDto([{ task_slug: "stroop", task_version: "1.0.0" }]));
    apiMocks.resumableSession.mockResolvedValue(sessionDto([run("stroop", true, 4)]));

    const session = useApiSession();
    await session.loadPlan();

    expect(session.resumable.value).toBe(true);
    expect(session.resumableProgress.value).toEqual({ completed: 1, total: 1 });
  });

  it("treats a 404 from resumableSession as no resumable session", async () => {
    apiMocks.todayPlan.mockResolvedValue(planDto([{ task_slug: "stroop", task_version: "1.0.0" }]));
    apiMocks.resumableSession.mockRejectedValue(new ApiError("no_resumable_session", "none", 404));

    const session = useApiSession();
    await session.loadPlan();

    expect(session.resumable.value).toBe(false);
  });
});
