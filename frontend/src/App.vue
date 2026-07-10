<script setup lang="ts">
import { ref } from "vue";

import { useTrainingStore } from "./shared/useTrainingStore";
import FamilyView from "./features/family/FamilyView.vue";
import ProgressView from "./features/progress/ProgressView.vue";
import SessionView from "./features/session/SessionView.vue";
import SettingsView from "./features/settings/SettingsView.vue";
import TodayView from "./features/today/TodayView.vue";

type TabId = "today" | "session" | "progress" | "family" | "settings";

const activeTab = ref<TabId>("today");
const store = useTrainingStore();

const tabs: Array<{ id: TabId; label: string }> = [
  { id: "today", label: "今日" },
  { id: "session", label: "训练" },
  { id: "progress", label: "趋势" },
  { id: "family", label: "家庭" },
  { id: "settings", label: "设置" },
];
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
          {{ tab.label }}
        </button>
      </nav>
    </aside>

    <main id="main-content" class="main-surface" tabindex="-1">
      <TodayView v-if="activeTab === 'today'" @start="activeTab = 'session'" />
      <SessionView v-else-if="activeTab === 'session'" />
      <ProgressView v-else-if="activeTab === 'progress'" />
      <FamilyView v-else-if="activeTab === 'family'" />
      <SettingsView v-else />
    </main>
  </div>
</template>
