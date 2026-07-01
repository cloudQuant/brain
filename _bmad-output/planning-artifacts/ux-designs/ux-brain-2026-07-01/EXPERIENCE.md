---
title: BrainDaily EXPERIENCE
status: draft
created: 2026-07-01
updated: 2026-07-01
sources:
  - ../../prds/prd-brain-2026-07-01/prd.md
  - DESIGN.md
---

# EXPERIENCE.md：BrainDaily

## Foundation

BrainDaily 是移动优先的 Web/PWA 产品，桌面端增强趋势分析和开发者文档。视觉身份引用 `DESIGN.md`，核心体验原则是：用户 1 次点击开始今天，10-15 分钟完成，结束后只看到必要反馈。

MVP 不把用户导入复杂课程体系。首页、训练、趋势、设置是四个核心表面。

## Information Architecture

```text
/
  /today              今日训练
  /session/:id        训练执行
  /progress           趋势看板
  /tasks              任务库
  /settings           偏好、隐私、导出
  /family             家庭摘要授权
  /docs/contribute    开源贡献入口
```

首屏优先级：

1. 今日是否完成。
2. 开始/继续按钮。
3. 预计剩余时间。
4. 本周连续性。
5. 趋势摘要。

## Voice and Tone

文案短、具体、低压力。

- 完成：“今天完成 12 分钟训练。”
- 解释：“这组任务主要练注意控制和工作记忆。”
- 调整：“明天会稍微降低速度，先把正确率稳住。”
- 免责声明：“此结果仅用于个人趋势跟踪，不代表医疗诊断。”

避免：“你的大脑年龄”“同龄人排名”“你退步了”“坚持否则脑子会衰退”。

## Component Patterns

- **Start Panel:** 固定显示今日计划和主按钮；按钮高度引用 `{components.button_min_height}`。
- **Task Rule Sheet:** 每个任务开始前用 3 行以内说明规则，提供练习按钮。
- **Session Shell:** 顶部为进度与暂停，中央为刺激区，底部为响应区；训练期间不显示复杂导航。
- **Result Sheet:** 显示完成状态、训练域、个人趋势、下一步，不显示复杂图表。
- **Trend Dashboard:** 默认按 Domain 分组，强调“数据不足”“稳定”“提升”“波动”，不做临床判断。

## State Patterns

- **Loading:** 使用骨架屏，不显示会移动布局的 spinner。
- **Offline:** 本地保存 Session，恢复联网后同步；若 MVP 不做离线同步，则明确提示“本次保存在本机”。
- **Interrupted:** 显示“今天还剩 X 分钟”，允许继续或结束。
- **Low Performance:** 显示策略提示和降难度说明，不显示失败页。
- **Data Insufficient:** 趋势图至少需要 3 次有效 Session 才显示方向。
- **Privacy Sensitive:** 导出、删除、家庭授权均需要二次确认。

## Interaction Primitives

- 所有训练响应控件可键盘操作。
- 颜色任务必须支持文字、位置或图案替代。
- 限时任务先提供练习轮。
- 暂停按钮始终在同一位置。
- 退出训练时显示“保存已完成部分 / 放弃本次”的明确选择。

## Accessibility Floor

- 目标 WCAG 2.2 AA。
- 触控目标不小于 `{components.touch_target}`。
- 焦点状态使用 `{components.focus_ring}`。
- 默认字号 `{typography.base}`，可在设置放大。
- 支持 `prefers-reduced-motion`。
- 所有音频任务提供视觉等价。
- 训练结果不依赖红绿颜色区分。

## Key Flows

### Flow A: First Try

1. 用户打开首页。
2. 选择“先试一次”。
3. 设置字号/声音/动画。
4. 进入 1 个练习轮。
5. 完成 3 个短任务。
6. 看到完成反馈和保存进度选项。

**Climax:** 用户在不注册的情况下完成一次训练并理解训练目的。

### Flow B: Daily Routine

1. 用户打开 `/today`。
2. 系统显示今日计划和预计 12 分钟。
3. 用户点击开始。
4. 逐个 Task 执行，Session Shell 保持稳定。
5. 结束后展示趋势摘要。
6. 系统保存难度调整。

**Climax:** 用户完成后知道“今天练了什么，明天会怎么调”。

### Flow C: Family Summary

1. 用户在设置中开启家庭摘要。
2. 输入家庭成员邮箱。
3. 选择共享范围：完成率、趋势摘要、提醒状态。
4. Family Viewer 打开 `/family`。
5. 查看月度摘要。

**Climax:** 家庭成员获得支持照护的信息，但不能看到原始试次或医疗判断。

### Flow D: Contributor Adds Task

1. 贡献者阅读任务 SDK。
2. 创建 Task metadata。
3. 编写评分函数和测试。
4. 本地运行模拟 Session。
5. 提交 PR。

**Climax:** CI 验证任务可访问性、schema 和评分稳定性。

## Responsive & Platform

移动端：单列，底部导航最多 4 项。桌面端：今日训练和趋势可以并列。PWA 可安装，但 MVP 不要求完整离线同步。

## Product-Specific Concerns

- **认知负荷:** 训练规则必须可快速理解，复杂规则分练习轮。
- **情绪安全:** 反馈强调可调整而非失败。
- **数据信任:** 趋势页面解释数据来源和限制。
- **开源信任:** 任务库显示训练依据、评分和版本。

## Open UX Questions

1. 是否将 Family Summary 放入 MVP？
2. 是否做完全离线的 PWA Session 队列？
3. 是否需要面向研究者的原始 Trial 可视化页面？
