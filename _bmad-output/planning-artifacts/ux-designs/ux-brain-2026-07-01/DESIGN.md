---
title: BrainDaily DESIGN
status: draft
created: 2026-07-01
updated: 2026-07-01
tokens:
  colors:
    background: "#F7F8FA"
    surface: "#FFFFFF"
    text: "#1F2933"
    muted: "#64748B"
    primary: "#2364AA"
    success: "#2E7D59"
    attention: "#B7791F"
    danger: "#B42318"
    focus: "#7C3AED"
  typography:
    family: "system-ui, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
    base: "18px"
    compact: "16px"
    display: "28px"
    line_height: "1.5"
  rounded:
    control: "8px"
    card: "8px"
    modal: "8px"
  spacing:
    xs: "4px"
    sm: "8px"
    md: "16px"
    lg: "24px"
    xl: "32px"
  components:
    button_min_height: "48px"
    touch_target: "44px"
    focus_ring: "3px solid #7C3AED"
---

# DESIGN.md：BrainDaily

## Brand & Style

BrainDaily 的视觉方向是“安静、可信、可坚持”。它不是竞技游戏，也不是医疗系统。界面应该像一个清晰的每日训练工具：少装饰、强可读、反馈明确、鼓励但不过度兴奋。

品牌语气避免“变聪明”“逆转衰老”“防痴呆”等绝对化表达。推荐使用“今天完成”“趋势稳定”“保持节奏”“明天轻一点”等低压力语言。

## Colors

颜色用于结构和反馈，不用于制造刺激。主色为蓝色，表示可信和操作入口；绿色表示完成；琥珀色表示注意或建议；红色只用于错误和风险；紫色用于焦点状态，避免与成功/错误混淆。

颜色不得作为唯一信息通道。所有正确/错误反馈必须同时有图标、文字或形状变化。训练任务中的颜色刺激要提供色觉友好选项。

## Typography

默认字号 18px，紧凑区域最低 16px。面向中老年用户的核心训练界面允许 20px 以上字号。所有正文行高不低于 1.5，按钮和任务选项不得因翻译或长词溢出。

页面标题不使用营销式巨大字号；工具型界面应保持密度适中，优先服务扫描、开始训练和查看趋势。

## Layout & Spacing

主界面采用单列优先的移动端布局，桌面端最多两栏：左侧训练/趋势主内容，右侧今日计划或历史摘要。避免卡片套卡片。重复项目可以使用卡片，但页面区块应是全宽带状或无框布局。

训练界面必须稳定布局，刺激区、响应区、进度区尺寸固定，避免 hover、倒计时、错误提示导致布局跳动。

## Elevation & Depth

只使用轻量阴影区分可操作面板。不要使用玻璃拟态、渐变球、光斑背景或强装饰插画。训练时背景保持低干扰。

## Shapes

圆角统一为 8px 或更小。按钮使用常见图标加文本；只在命令明确时使用纯文本按钮。关键训练输入使用大按钮、数字格或方向控件，不使用小链接。

## Components

- **PrimaryButton:** 用于“开始今天”“继续训练”“保存设置”。
- **IconButton:** 用于声音、暂停、退出、帮助；必须有 tooltip 和 aria-label。
- **SegmentedControl:** 用于“标准 / 轻量 / 练习”模式。
- **TaskTile:** 展示任务名称、认知域、预计时长、状态。
- **ProgressTrend:** 展示个人趋势，不展示排名。
- **SafetyNotice:** 医疗免责声明和数据隐私提示。
- **FamilySummaryCard:** 只展示授权摘要，不展示原始试次。

## Do's and Don'ts

**Do**

- 用清晰的完成反馈替代夸张奖励。
- 用个人趋势替代同龄排名。
- 用“可跳过”“轻量训练”降低失败感。
- 在训练前给用户足够时间理解规则。

**Don't**

- 不使用“智商提升”“逆转衰老”“预防痴呆”等绝对化文案。
- 不用排行榜制造焦虑。
- 不让动效或声音成为完成任务的必要条件。
- 不把医疗免责声明藏在页脚。

