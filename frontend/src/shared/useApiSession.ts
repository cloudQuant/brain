import { computed, ref } from "vue";

import { api, type DailyPlanDto, type ProgressSummaryDto, type TrialDto } from "./api";
import { useAuthStore } from "./useAuthStore";

/**
 * API-backed training session controller. Active when the user is
 * authenticated; otherwise the guest falls back to the local store.
 *
 * Mirrors the local store's surface (currentItem, progressPercent, complete
 * signals) so SessionView can treat both paths uniformly, while shipping
 * trials to the backend telemetry pipeline (AD-2).
 */
export function useApiSession() {
  const auth = useAuthStore();
  const plan = ref<DailyPlanDto | null>(null);
  const sessionId = ref<string | null>(null);
  const completedTaskSlugs = ref<string[]>([]);
  const runIds = ref<Record<string, string>>({});
  const bufferedTrials = ref<Record<string, TrialDto[]>>({});
  const progress = ref<ProgressSummaryDto | null>(null);
  const pendingTrials = ref<TrialDto[]>([]);
  let sessionPromise: Promise<void> | null = null;

  const currentItem = computed(() =>
    plan.value?.items.find((item) => !completedTaskSlugs.value.includes(item.task_slug)) ?? null,
  );
  const progressPercent = computed(() => {
    if (!plan.value || plan.value.items.length === 0) return 0;
    return Math.round((completedTaskSlugs.value.length / plan.value.items.length) * 100);
  });
  const isComplete = computed(() => plan.value !== null && currentItem.value === null);

  async function loadPlan(): Promise<void> {
    plan.value = await api.todayPlan();
  }

  async function ensureSession(): Promise<void> {
    if (sessionId.value || !plan.value) {
      return;
    }
    // Race guard: concurrent callers (ensureApiReady + startTask watcher) share
    // one in-flight createSession so we never end up with two sessions.
    if (!sessionPromise) {
      sessionPromise = (async () => {
        const created = await api.createSession(plan.value!.id);
        sessionId.value = created.id;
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
    const run = await api.createTaskRun(sessionId.value, taskSlug, taskVersion);
    runIds.value = { ...runIds.value, [taskSlug]: run.id };
    pendingTrials.value = [];
  }

  function bufferTrial(trial: TrialDto): void {
    pendingTrials.value = [...pendingTrials.value, trial];
  }

  async function completeTask(taskSlug: string): Promise<void> {
    if (sessionId.value && runIds.value[taskSlug]) {
      const trials = pendingTrials.value;
      if (trials.length > 0) {
        await api.submitTrials(sessionId.value, runIds.value[taskSlug], trials);
      }
    }
    completedTaskSlugs.value = [...completedTaskSlugs.value, taskSlug];
    pendingTrials.value = [];
  }

  async function completeSession(): Promise<void> {
    if (!sessionId.value) {
      return;
    }
    await api.completeSession(sessionId.value);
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
    completedTaskSlugs,
    currentItem,
    progressPercent,
    isComplete,
    progress,
    loadPlan,
    ensureSession,
    startTask,
    bufferTrial,
    completeTask,
    completeSession,
    loadProgress,
  };
}
