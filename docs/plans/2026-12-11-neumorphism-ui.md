# Neumorphism UI 改造实现计划

> **Superseded（2026-12-11）：** 新拟物派经用户确认不适合本智能体前端，已由「蓝图控制台 + 黑白双主题」重构取代。本文件仅保留为历史记录，请勿按此继续执行。新规范见 `docs/specs/UI.md` v2.0。

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 将 AgentToBS 前端由深色工业风整体改为新拟物派（Soft UI）风格，严格遵循 `docs/specs/UI.md`，功能不变。

**Architecture:** 用单一 `web/src/styles.css` 重写设计系统（CSS 变量 + 阴影工具类 + 组件样式），`App.tsx` 仅做少量结构微调以承载光源标识；页面组件 `Settings/Chat/Sessions` 保持逻辑不变。

**Tech Stack:** React 18 + TypeScript + Vite，纯 CSS（不引入 UI 库）。

---

### Task 1: 重写设计系统变量与基础层

**Files:** Modify `web/src/styles.css`

**Step 1:** 替换 `:root`：基底 `#e0e5ec`、阴影变量 `--shadow-raised` / `--shadow-raised-sm` / `--shadow-inset` / `--shadow-inset-deep`、强调色与字体栈；`color-scheme: light`。

**Step 2:** 移除网格背景与暗色滚动条；body 用纯 `#e0e5ec`；滚动条改为浅色凹槽风格。

**Step 3:** 全局按钮基础：无边框、圆角 14px、凸面阴影、hover 阴影减弱（无 translate）、`transition: box-shadow .3s ease-in-out`。

**Step 4:** 运行 `npm run build --prefix web`，确认无 CSS 语法错误。

### Task 2: 侧栏与顶栏拟物化

**Files:** Modify `web/src/styles.css`, `web/src/App.tsx`

**Step 1:** `.rail` 改为同色凸面面板；`.brand-mark` 改为带内凹圆环的圆形徽章；`.nav-item` 选中态切凹面 + 紫色文字，未选中为平坦/微凸。

**Step 2:** `.rail-status` 的状态点用紫色/灰色的凸面小圆；`.topbar` 改为凸面长条；`.slash` 与 `.divider` 保留但改为柔色。

**Step 3:** `App.tsx` 顶栏加入光源标识 `<span className="light-source">` 与 CSS 圆形光影，呼应"左上光源"主题。

**Step 4:** 构建验证。

### Task 3: 面板、表单与设置页

**Files:** Modify `web/src/styles.css`

**Step 1:** `.panel` 改为凸面圆角大卡片（20–28px），移除伪元素直角装饰与边框；`.panel-head` 序号改为凸面小徽章。

**Step 2:** `.field input`、`.mcp-url`、`.composer textarea` 改为深凹面；`.field input[type=range]` 轨道凹面、滑块凸面。

**Step 3:** `.btn.primary` 去实心填充，改紫色文字 + 紫色圆点/左色条；`.btn.danger` 用珊瑚文字；`.notice` 用左色条 + 柔凸面。

**Step 4:** `.model-chip` 选中态切凹面 + 紫色文字；`.toggle` 外轨道凹面、滑块凸面。

**Step 5:** 构建验证。

### Task 4: 聊天页与会话页组件

**Files:** Modify `web/src/styles.css`

**Step 1:** `.message` 改凸面卡片 + 左侧 4px 强调色条（用户紫 / Agent 青绿）；`.welcome-mark` 做双层光影圆形浮雕。

**Step 2:** `.tool-row` 凹面小卡；`.todo-row` 用凸面小方框 + 完成态凹面；`.sub-row` 凸面胶囊。

**Step 3:** `.session-item` 凸面卡、active 切凹面；`.record-row` 按角色左色条；`.memory-block` 深凹面。

**Step 4:** `.error-strip` 珊瑚左色条 + 凹面；`.caret` 用紫色闪烁块。

### Task 5: 响应式、动效与验证

**Files:** Modify `web/src/styles.css`

**Step 1:** 保留 1100px / 760px 断点，改为浅色拟物布局；窄屏侧栏收窄为凸面条。

**Step 2:** 入场动画改为轻微淡入 + 阴影呼吸，遵守 `prefers-reduced-motion`。

**Step 3:** 运行 `python -m pytest -q`（44 项）与 `npm run build --prefix web`，确保功能与构建不回归。

**Step 4:** 临时启动后端，用 Playwright（Edge channel）截取三页 1440×900 截图并检查：同色基底、双向阴影、无边框、无溢出。按截图结果微调。

**Step 5:** 提交 git（不推送，除非用户要求）。
