import type { Component } from "vue";

import AuditoryMemoryTask from "../features/tasks/AuditoryMemoryTask.vue";
import BodyScanTask from "../features/tasks/BodyScanTask.vue";
import DelayedRecallTask from "../features/tasks/DelayedRecallTask.vue";
import DecisionMakingTask from "../features/tasks/DecisionMakingTask.vue";
import DigitSpanTask from "../features/tasks/DigitSpanTask.vue";
import DualTask from "../features/tasks/DualTask.vue";
import FaceRecognitionTask from "../features/tasks/FaceRecognitionTask.vue";
import MindfulBreathingTask from "../features/tasks/MindfulBreathingTask.vue";
import NBackTask from "../features/tasks/NBackTask.vue";
import PlaceholderTask from "../features/tasks/PlaceholderTask.vue";
import PrecisionReactionTask from "../features/tasks/PrecisionReactionTask.vue";
import SchulteTask from "../features/tasks/SchulteTask.vue";
import StroopTask from "../features/tasks/StroopTask.vue";
import VisualSearchTask from "../features/tasks/VisualSearchTask.vue";
import WordFluencyTask from "../features/tasks/WordFluencyTask.vue";

/**
 * Registry of implemented task components keyed by task slug (AD-4 task plugin
 * boundary). Slugs absent here render the PlaceholderTask, so the daily plan
 * keeps its shape while unimplemented tasks are honestly marked.
 */
export const taskComponents: Record<string, Component> = {
  "visual-n-back": NBackTask,
  stroop: StroopTask,
  "schulte-table": SchulteTask,
  "visual-search": VisualSearchTask,
  "delayed-recall": DelayedRecallTask,
  // Experimental tasks
  "digit-span": DigitSpanTask,
  "dual-task": DualTask,
  "word-fluency": WordFluencyTask,
  "face-recognition": FaceRecognitionTask,
  "precision-reaction": PrecisionReactionTask,
  "auditory-memory": AuditoryMemoryTask,
  "decision-making": DecisionMakingTask,
  "mindful-breathing": MindfulBreathingTask,
  "body-scan": BodyScanTask,
};

export function getTaskComponent(slug: string): Component {
  return taskComponents[slug] ?? PlaceholderTask;
}

export function isTaskImplemented(slug: string): boolean {
  return slug in taskComponents;
}
