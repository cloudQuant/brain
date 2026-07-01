---
title: BrainDaily Research and OSS Notes
status: draft
created: 2026-07-01
updated: 2026-07-01
---

# BrainDaily 研究与开源参考

## 科学依据边界

BrainDaily 的产品表述应采用“支持脑健康习惯”“训练个人认知任务表现”“跟踪个人趋势”，避免“治疗”“诊断”“保证预防痴呆”“逆转衰老”等医疗化承诺。

可引用的一手或权威来源：

- Scientific Reports: *Measuring and increasing the brain health span across adulthood*，BrainHealth Project 追踪 3,966 名 19-94 岁成年人，研究了 BrainHealth Index、训练参与和长期变化。https://www.nature.com/articles/s41598-026-51403-3
- JMIR Serious Games: INHANCE RCT 使用 FEOBV PET 观察老年人计算机化认知训练后胆碱能指标变化。https://games.jmir.org/2025/1/e75161/
- Science: *Identification of proliferating neural progenitors in the adult human hippocampus*，支持成人海马神经发生相关研究背景。https://www.science.org/doi/10.1126/science.adu9575
- NIH/NIA 新闻：速度训练与长期痴呆诊断延迟存在研究线索，但仍需更多研究。https://www.nih.gov/news-events/news-releases/cognitive-speed-training-over-weeks-may-delay-diagnosis-dementia-over-decades
- Alzheimer's Society: 脑训练预防痴呆证据仍有限，应谨慎表述。https://www.alzheimers.org.uk/about-dementia/managing-the-risk-of-dementia/additional-treatments-for-dementia-risk/brain-training

## 开源参考项目

| Project | Value | License Risk |
| --- | --- | --- |
| https://github.com/brain-workshop/brainworkshop | Dual N-Back 成熟实现，参考训练流程和统计 | GPL-2.0，MIT 主仓不可直接复制代码 |
| https://github.com/loethen/freefocusgames | Dual N-Back、Stroop、Schulte Web 合集 | 未在 API 结果中识别明确 SPDX，使用前需人工查 LICENSE |
| https://github.com/ObservedObserver/open-recall | N-Back Web 任务、历史记录 | AGPL-3.0，不可直接混入 MIT 闭源扩展 |
| https://github.com/LessUp/mind-gym | PWA、FSRS、N-Back、自适应 | MIT，可优先参考结构 |
| https://github.com/padenbeck/Brain | 综合认知训练平台方向 | MIT，可参考产品范围 |
| https://github.com/jspsych/jsPsych | 浏览器行为实验框架 | MIT，可借鉴任务实验设计 |
| https://github.com/open-cogsci/OpenSesame | 心理实验构建器 | GPL-3.0，仅参考概念 |
| https://github.com/psychopy/psychopy | 心理/神经科学实验工具 | GPL-3.0，仅参考概念 |

## 推荐训练模块来源映射

- Working memory: Brain Workshop, open-recall, N-Back-for-Matlab。
- Attention control: Stroop, Schulte Table, Go/No-Go。
- Processing speed: 视觉搜索、中心-周边辨别、UFOV-like 任务；未找到成熟可直接复用的 Double Decision 开源替代。
- Delayed recall: mind-gym 的间隔重复思路 + 自定义词/图材料。
- Wellbeing reflection: BrainHealth Project 的 BHI 维度启发，但 BrainDaily 只做个人轻量趋势，不复刻 BHI。

## 技术版本核对

- FastAPI 0.138.2：PyPI 最新发布于 2026-06-29。
- Vue 3.5.39：npm 最新版本。
- Vite 8.1.2：npm latest。
- MySQL 8.4 LTS：Oracle 当前 LTS 方向。
- MongoDB 8.0/8.2：8.0 为生产基线，8.2 为 minor release，可在实现时按部署环境选择。
- OWASP ASVS 5.0：2025-05 发布，可作为安全需求基线。
- W3C WAI older users / WCAG：用于适老化和可访问性设计。

## Product Claim Rules

1. 可以说“训练任务表现提升”“个人趋势改善”“支持坚持脑力活动”。
2. 谨慎说“可能帮助维持认知活力”，必须附带来源和限制。
3. 不说“预防痴呆”“治疗记忆衰退”“逆转十年衰老”作为产品承诺。
4. 报告页必须显示“非医疗诊断，仅供个人趋势参考”。
5. 高级功能中的 AI 教练不得提供医疗建议。

