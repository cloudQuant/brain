import type { TaskMetadata } from "./types";

export const taskRegistry: TaskMetadata[] = [
  {
    slug: "visual-n-back",
    name: "Visual N-Back",
    version: "1.0.0",
    domain: "working_memory",
    status: "stable",
    defaultMinutes: 3,
    inputModes: ["keyboard", "touch"],
    accessibility: {
      largeTargets: true,
      reducedMotionSafe: true,
      audioOptional: true,
    },
    description: "位置匹配工作记忆训练，支持 n=1 到 n=3。",
  },
  {
    slug: "stroop",
    name: "Stroop",
    version: "1.0.0",
    domain: "attention_control",
    status: "stable",
    defaultMinutes: 2,
    inputModes: ["keyboard", "touch"],
    accessibility: {
      largeTargets: true,
      reducedMotionSafe: true,
      colorBlindMode: true,
    },
    description: "颜色-文字冲突判断任务，训练抑制控制。",
  },
  {
    slug: "schulte-table",
    name: "Schulte Table",
    version: "1.0.0",
    domain: "attention_control",
    status: "stable",
    defaultMinutes: 2,
    inputModes: ["touch", "keyboard"],
    accessibility: {
      largeTargets: true,
      reducedMotionSafe: true,
      colorBlindMode: true,
    },
    description: "按顺序寻找数字，训练视觉搜索和注意稳定性。",
  },
  {
    slug: "visual-search",
    name: "Visual Search",
    version: "1.0.0",
    domain: "processing_speed",
    status: "stable",
    defaultMinutes: 3,
    inputModes: ["keyboard", "touch"],
    accessibility: {
      largeTargets: true,
      reducedMotionSafe: true,
      audioOptional: true,
    },
    description: "开源视觉搜索任务，训练处理速度和周边注意。",
  },
  {
    slug: "delayed-recall",
    name: "Delayed Recall",
    version: "1.0.0",
    domain: "delayed_recall",
    status: "stable",
    defaultMinutes: 3,
    inputModes: ["keyboard", "touch", "voice_optional"],
    accessibility: {
      largeTargets: true,
      reducedMotionSafe: true,
      audioOptional: true,
    },
    description: "短词或短句延迟回忆，支持会话内 3-8 分钟后召回。",
  },
];

export function taskBySlug(slug: string): TaskMetadata | undefined {
  return taskRegistry.find((task) => task.slug === slug);
}
