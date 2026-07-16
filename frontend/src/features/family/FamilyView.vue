<script setup lang="ts">
import { onMounted, ref } from "vue";

import { api, ApiError, type FamilySummaryDto, type IncomingGrantDto, type OutgoingGrantDto } from "../../shared/api";
import { useAuthStore } from "../../shared/useAuthStore";

const auth = useAuthStore();
const viewerEmail = ref("");
const outgoing = ref<OutgoingGrantDto[]>([]);
const incoming = ref<IncomingGrantDto[]>([]);
const selectedSummary = ref<FamilySummaryDto | null>(null);
const errorMsg = ref<string | null>(null);
const notice = ref<string | null>(null);

async function refresh() {
  if (!auth.isAuthenticated) {
    return;
  }
  try {
    const [out, inc] = await Promise.all([api.listOutgoingGrants(), api.listIncomingGrants()]);
    outgoing.value = out;
    incoming.value = inc;
  } catch (exc) {
    errorMsg.value = exc instanceof Error ? exc.message : "加载失败";
  }
}

async function grant() {
  errorMsg.value = null;
  notice.value = null;
  try {
    await api.grantConsent(viewerEmail.value);
    viewerEmail.value = "";
    notice.value = "已授权对方查看你的月度摘要。";
    await refresh();
  } catch (exc) {
    errorMsg.value = exc instanceof ApiError ? exc.message : "授权失败";
  }
}

async function revoke(viewerUserId: string) {
  try {
    await api.revokeConsent(viewerUserId);
    await refresh();
  } catch (exc) {
    errorMsg.value = exc instanceof Error ? exc.message : "撤销失败";
  }
}

async function viewSummary(userId: string) {
  errorMsg.value = null;
  selectedSummary.value = null;
  try {
    selectedSummary.value = await api.familySummary(userId);
  } catch (exc) {
    errorMsg.value = exc instanceof ApiError ? exc.message : "查看失败";
  }
}

async function generateReport(userId: string) {
  errorMsg.value = null;
  notice.value = null;
  try {
    const report = await api.generateMonthlyReport(userId);
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `braindaily-monthly-report-${userId}.json`;
    link.click();
    URL.revokeObjectURL(url);
    notice.value = "月度报告已下载。";
  } catch (exc) {
    errorMsg.value = exc instanceof ApiError ? exc.message : "报告生成失败";
  }
}

onMounted(refresh);
</script>

<template>
  <section class="view-stack">
    <header class="page-header">
      <div>
        <p class="eyebrow">Family Viewer</p>
        <h1>家庭</h1>
      </div>
    </header>

    <p v-if="!auth.isAuthenticated" class="disclaimer">请登录后使用家庭分享功能。</p>

    <template v-else>
      <p v-if="notice" class="auth-hint" data-testid="family-notice" aria-live="polite">{{ notice }}</p>
      <p v-if="errorMsg" class="schulte-feedback" data-testid="family-error" aria-live="polite">{{ errorMsg }}</p>

      <section class="settings-panel">
        <h2>我的授权</h2>
        <p class="auth-hint">授权后，对方可查看你的非医疗化月度摘要（不含原始试次，NFR-11）。</p>
        <form class="auth-form" @submit.prevent="grant">
          <label>
            对方邮箱
            <input v-model="viewerEmail" type="email" required data-testid="grant-email" autocomplete="email" />
          </label>
          <button class="primary-action" type="submit" data-testid="grant-submit">授权</button>
        </form>
        <ul v-if="outgoing.length" class="grant-list" data-testid="outgoing-grants">
          <li v-for="grant in outgoing" :key="grant.viewer_user_id">
            <span>{{ grant.viewer_email }}</span>
            <button
              class="secondary-action danger"
              type="button"
              :data-testid="`revoke-${grant.viewer_user_id}`"
              @click="revoke(grant.viewer_user_id)"
            >
              撤销
            </button>
          </li>
        </ul>
      </section>

      <section class="settings-panel">
        <h2>家人摘要</h2>
        <p class="auth-hint">以下家人已授权你查看他们的训练坚持情况。</p>
        <ul v-if="incoming.length" class="grant-list" data-testid="incoming-grants">
          <li v-for="grant in incoming" :key="grant.user_id">
            <span>{{ grant.user_email }}</span>
            <button
              class="secondary-action"
              type="button"
              :data-testid="`view-${grant.user_id}`"
              @click="viewSummary(grant.user_id)"
            >
              查看
            </button>
          </li>
        </ul>
        <p v-else class="auth-hint">暂无家人授权。</p>
        <div v-if="selectedSummary" class="summary-band" data-testid="family-summary">
          <div>
            <span class="metric-value">{{ selectedSummary.completed_sessions }}</span>
            <span class="metric-label">完成会话</span>
          </div>
          <div>
            <span class="metric-value">{{ selectedSummary.total_trials }}</span>
            <span class="metric-label">试次</span>
          </div>
          <div>
            <span class="metric-value">
              {{ selectedSummary.overall_accuracy !== null ? Math.round(selectedSummary.overall_accuracy * 100) + "%" : "—" }}
            </span>
            <span class="metric-label">正确率</span>
          </div>
        </div>
        <p v-if="selectedSummary" class="disclaimer">{{ selectedSummary.disclaimer }}</p>
        <div class="report-actions">
          <button class="secondary-action" type="button" @click="selectedSummary && generateReport(selectedSummary.user_id)">
            📄 下载月度报告
          </button>
        </div>
      </section>
    </template>
  </section>
</template>
