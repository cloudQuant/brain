---
title: BrainDaily Planning Index
created: 2026-07-01
updated: 2026-07-01
---

# BrainDaily 规划文档索引

本项目使用 BMAD 风格组织规划文档。当前文档均位于 `_bmad-output/planning-artifacts`。

## 文档

- [产品说明书](../_bmad-output/planning-artifacts/briefs/brief-brain-2026-07-01/brief.md)
- [需求规格 PRD](../_bmad-output/planning-artifacts/prds/prd-brain-2026-07-01/prd.md)
- [UX 视觉设计 DESIGN.md](../_bmad-output/planning-artifacts/ux-designs/ux-brain-2026-07-01/DESIGN.md)
- [UX 体验设计 EXPERIENCE.md](../_bmad-output/planning-artifacts/ux-designs/ux-brain-2026-07-01/EXPERIENCE.md)
- [架构 Spine](../_bmad-output/planning-artifacts/architecture/architecture-brain-2026-07-01/ARCHITECTURE-SPINE.md)
- [技术设计文档](../_bmad-output/planning-artifacts/architecture/architecture-brain-2026-07-01/solution-design.md)
- [开发路线与 Epic 草案](../_bmad-output/planning-artifacts/roadmap/implementation-roadmap.md)
- [研究与开源参考](../_bmad-output/planning-artifacts/research-notes.md)

## 当前关键决策

- 技术栈：FastAPI + Vue 3 + MySQL + MongoDB。
- 产品定位：认知训练与脑健康习惯支持，不做医疗诊断或治疗。
- MVP 训练时长：每日 10-15 分钟。
- 数据边界：MySQL 保存关系型业务事实，MongoDB 保存训练 telemetry。
- 开源策略：核心训练和自部署能力开源，高级功能通过可选服务扩展。

## 下一步建议

1. 运行 BMAD `bmad-create-epics-and-stories`，把 PRD 和架构拆成正式开发故事。
2. 建立 monorepo scaffold。
3. 先实现 Task runtime 和两个最小训练任务，验证 Session telemetry。
4. 再接入 Daily Plan、自适应难度和趋势看板。
