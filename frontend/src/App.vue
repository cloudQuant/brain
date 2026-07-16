<script setup lang="ts">
import { ref } from "vue";

import { useTrainingStore } from "./shared/useTrainingStore";
import FamilyView from "./features/family/FamilyView.vue";
import ProgressView from "./features/progress/ProgressView.vue";
import SessionView from "./features/session/SessionView.vue";
import SettingsView from "./features/settings/SettingsView.vue";
import TodayView from "./features/today/TodayView.vue";
import BaselineView from "./features/baseline/BaselineView.vue";
import GamificationView from "./features/gamification/GamificationView.vue";
import WellbeingView from "./features/wellbeing/WellbeingView.vue";
import ReminderView from "./features/reminders/ReminderView.vue";
import MindfulnessView from "./features/mindfulness/MindfulnessView.vue";

type TabId = "today" | "session" | "progress" | "family" | "settings" | "baseline" | "gamification" | "wellbeing" | "reminder" | "mindfulness";

const activeTab = ref<TabId>("today");
const selectedTaskSlug = ref<string | null>(null);
const store = useTrainingStore();

const tabs: Array<{ id: TabId; label: string; icon: string }> = [
  { id: "today", label: "今日", icon: "📋" },
  { id: "session", label: "训练", icon: "🎯" },
  { id: "progress", label: "趋势", icon: "📈" },
  { id: "gamification", label: "成就", icon: "🏆" },
  { id: "wellbeing", label: "健康", icon: "🌿" },
  { id: "mindfulness", label: "正念", icon: "🧘" },
  { id: "family", label: "家庭", icon: "👨‍👩‍👧‍👦" },
  { id: "reminder", label: "提醒", icon: "🔔" },
  { id: "settings", label: "设置", icon: "⚙️" },
];

function startSession(taskSlug?: string) {
  selectedTaskSlug.value = taskSlug ?? null;
  activeTab.value = "session";
}

function handleBaselineComplete() {
  activeTab.value = "today";
}
</script>

<template>
  <div class="app-shell" :class="{ 'reduce-motion': store.reducedMotion }">
    <a class="skip-link" href="#main-content">跳到主内容</a>

    <aside class="sidebar" aria-label="主导航">
      <div class="brand">
        <span class="brand-mark">B</span>
        <span>BrainDaily</span>
      </div>
      <nav class="nav-tabs">
        <button
          v-for="tab in tabs"
          :key="tab.id"
          :data-testid="`nav-${tab.id}`"
          class="nav-tab"
          :class="{ active: activeTab === tab.id }"
          :aria-current="activeTab === tab.id ? 'page' : undefined"
          type="button"
          @click="activeTab = tab.id"
        >
          <span class="tab-icon">{{ tab.icon }}</span>
          <span class="tab-label">{{ tab.label }}</span>
        </button>
      </nav>
    </aside>

    <main id="main-content" class="main-surface" tabindex="-1">
      <TodayView v-if="activeTab === 'today'" @start="startSession" />
      <SessionView
        v-else-if="activeTab === 'session'"
        :selected-task-slug="selectedTaskSlug"
        @pause="activeTab = 'today'"
        @selected-task-complete="selectedTaskSlug = null"
      />
      <ProgressView v-else-if="activeTab === 'progress'" />
      <GamificationView v-else-if="activeTab === 'gamification'" />
      <WellbeingView v-else-if="activeTab === 'wellbeing'" />
      <MindfulnessView v-else-if="activeTab === 'mindfulness'" />
      <ReminderView v-else-if="activeTab === 'reminder'" />
      <BaselineView v-else-if="activeTab === 'baseline'" @complete="handleBaselineComplete" />
      <FamilyView v-else-if="activeTab === 'family'" />
      <SettingsView v-else />
    </main>
  </div>
</template>
