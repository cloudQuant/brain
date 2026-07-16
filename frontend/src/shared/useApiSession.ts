import { computed, ref } from "vue";

import { api, type DailyPlanDto, type ProgressSummaryDto, type SessionDto, type TrialDto } from "./api";
import { useAuthStore } from "./useAuthStore";

/**
 * API-backed training session controller. Active when the user is
 * authenticated; otherwise the guest falls back to the local store.
 *
 * FR-6 interruption & resume: a session is started once per plan (POST
 * /sessions is start-or-resume). On resume, completed task runs are skipped
 * (task-level resume) and an in-progress run is reused, continuing from the
 * next trial index (trial-level resume) - already-submitted trials are never
 * re-emitted, so there is no re-scoring.
 *
 * Mirrors the local store's surface (currentItem, progressPercent, complete
 * signals) so SessionView can treat both paths uniformly, while shipping
 * trials to the backend telemetry pipeline (AD-2).
 */
export function useApiSession() {
  const auth = useAuthStore();
  const plan = ref<DailyPlanDto | null>(null);
  const sessionId = ref<string | null>(null);
  const sessionReady = ref(false);
  const completedTaskSlugs = ref<string[]>([]);
  const runIds = ref<Record<string, string>>({});
  /** Per-task count of trials already submitted to an in-progress run. */
  const resumeOffsets = ref<Record<string, number>>({});
  /** The task currently in progress (drives mid-task trial flush on pause). */
  const currentTaskSlug = ref<string | null>(null);
  /** Resumable session for the Today screen affordance (FR-6), or null. */
  const resumableSession = ref<SessionDto | null>(null);
  const bufferedTrials = ref<Record<string, TrialDto[]>>({});
  const progress = ref<ProgressSummaryDto | null>(null);
  const pendingTrials = ref<TrialDto[]>([]);
  const completionPromises = new Map<string, Promise<void>>();
  let sessionPromise: Promise<void> | null = null;

  // currentItem is gated on sessionReady so the startTask watcher never targets
  // a completed task before the resumed task_runs have been rehydrated.
  const currentItem = computed(() => {
    if (!sessionReady.value || !plan.value) {
      return null;
    }
    return (
      plan.value.items.find((item) => !completedTaskSlugs.value.includes(item.task_slug)) ?? null
    );
  });
  const progressPercent = computed(() => {
    if (!plan.value || plan.value.items.length === 0) return 0;
    return Math.round((completedTaskSlugs.value.length / plan.value.items.length) * 100);
  });
  const isComplete = computed(
    () => sessionReady.value && plan.value !== null && currentItem.value === null,
  );

  const resumable = computed(() => resumableSession.value !== null);
  const resumableProgress = computed(() => {
    const session = resumableSession.value;
    const total = plan.value?.items.length ?? 0;
    if (!session) {
      return { completed: 0, total };
    }
    const completed = session.task_runs.filter((run) => run.completed_at !== null).length;
    return { completed, total };
  });

  /** Rehydrate resume state from a resumed/started session's task runs. */
  function applyResumedSession(session: SessionDto): void {
    const done: string[] = [];
    const runs: Record<string, string> = {};
    const offsets: Record<string, number> = {};
    for (const run of session.task_runs) {
      if (run.completed_at) {
        done.push(run.task_slug);
      } else {
        // In-progress run: reuse it and continue from the next trial (FR-6).
        runs[run.task_slug] = run.id;
        offsets[run.task_slug] = run.trial_count;
      }
    }
    completedTaskSlugs.value = done;
    runIds.value = runs;
    resumeOffsets.value = offsets;
  }

  async function loadPlan(): Promise<void> {
    plan.value = await api.todayPlan();
    await loadResumable();
  }

  async function updatePlanSelection(selectedTaskSlugs: string[]): Promise<void> {
    plan.value = await api.updateTodayPlanSelection(selectedTaskSlugs);
    sessionId.value = null;
    sessionReady.value = false;
    completedTaskSlugs.value = [];
    runIds.value = {};
    resumeOffsets.value = {};
    currentTaskSlug.value = null;
    bufferedTrials.value = {};
    pendingTrials.value = [];
    resumableSession.value = null;
    completionPromises.clear();
  }

  async function loadResumable(): Promise<void> {
    if (!plan.value) {
      return;
    }
    try {
      resumableSession.value = await api.resumableSession(plan.value.id);
    } catch {
      resumableSession.value = null;
    }
  }

  async function ensureSession(): Promise<void> {
    if (sessionId.value || !plan.value) {
      return;
    }
    // Race guard: concurrent callers (ensureApiReady + startTask watcher) share
    // one in-flight createSession so we never end up with two sessions.
    if (!sessionPromise) {
      sessionPromise = (async () => {
        // POST /sessions is start-or-resume: a resumable session comes back
        // with its task_runs already populated.
        const session = await api.createSession(plan.value!.id);
        sessionId.value = session.id;
        applyResumedSession(session);
        sessionReady.value = true;
      })();
    }
    try {
      await sessionPromise;
    } finally {
      sessionPromise = null;
    }
  }

  async function startTask(taskSlug: string, taskVersion: string): Promise<void> {
    await ensureSession();
    if (!sessionId.value) {
      return;
    }
    currentTaskSlug.value = taskSlug;
    // Trial-level resume: reuse an in-progress run rather than creating a new
    // one (already-submitted trials stay, new trials append with higher indices).
    if (runIds.value[taskSlug]) {
      pendingTrials.value = [];
      return;
    }
    const run = await api.createTaskRun(sessionId.value, taskSlug, taskVersion);
    runIds.value = { ...runIds.value, [taskSlug]: run.id };
    pendingTrials.value = [];
  }

  /** How many trials of `taskSlug` were already submitted (0 for a fresh task). */
  function resumeOffsetFor(taskSlug: string): number {
    return resumeOffsets.value[taskSlug] ?? 0;
  }

  function bufferTrial(trial: TrialDto): void {
    // Use array push instead of creating new array to reduce memory allocation overhead
    pendingTrials.value.push(trial);
  }

  /** Flush buffered trials for the current task to the backend. */
  async function flushPendingTrials(): Promise<void> {
    const slug = currentTaskSlug.value;
    const runId = slug ? runIds.value[slug] : undefined;
    if (!sessionId.value || !runId || pendingTrials.value.length === 0) {
      return;
    }
    const trials = pendingTrials.value;
    pendingTrials.value = [];
    await api.submitTrials(sessionId.value, runId, trials);
  }

  async function performTaskCompletion(taskSlug: string): Promise<void> {
    const runId = runIds.value[taskSlug];
    if (sessionId.value && runId) {
      const trials = pendingTrials.value;
      if (trials.length > 0) {
        await api.submitTrials(sessionId.value, runId, trials);
      }
      pendingTrials.value = [];
      // Mark the run finished so a later resume skips it (FR-6: no re-scoring).
      await api.completeTaskRun(sessionId.value, runId);
    }
    completedTaskSlugs.value = [...completedTaskSlugs.value, taskSlug];
    pendingTrials.value = [];
  }

  function completeTask(taskSlug: string): Promise<void> {
    if (completedTaskSlugs.value.includes(taskSlug)) {
      return Promise.resolve();
    }
    const inFlight = completionPromises.get(taskSlug);
    if (inFlight) {
      return inFlight;
    }

    const completion = performTaskCompletion(taskSlug);
    completionPromises.set(taskSlug, completion);
    const cleanup = () => {
      if (completionPromises.get(taskSlug) === completion) {
        completionPromises.delete(taskSlug);
      }
    };
    void completion.then(cleanup, cleanup);
    return completion;
  }

  async function completeSession(): Promise<void> {
    if (!sessionId.value) {
      return;
    }
    await api.completeSession(sessionId.value);
  }

  /** FR-6: pause the in-progress session so it can be resumed later today.
   * Flushes in-progress trials first so trial-level resume continues from the
   * next trial rather than restarting the task. */
  async function interruptSession(): Promise<void> {
    if (!sessionId.value || isComplete.value) {
      return;
    }
    try {
      await flushPendingTrials();
      await api.interruptSession(sessionId.value);
    } catch {
      // Best-effort: a failed interrupt must not block the user leaving. The
      // session stays active and is still resumable on the next load.
    }
  }

  async function loadProgress(): Promise<void> {
    if (!auth.isAuthenticated) {
      return;
    }
    progress.value = await api.progress();
  }

  return {
    plan,
    sessionId,
    sessionReady,
    completedTaskSlugs,
    currentItem,
    progressPercent,
    isComplete,
    progress,
    resumable,
    resumableProgress,
    loadPlan,
    updatePlanSelection,
    loadResumable,
    ensureSession,
    startTask,
    resumeOffsetFor,
    bufferTrial,
    completeTask,
    completeSession,
    interruptSession,
    loadProgress,
  };
}
