# 蓝图控制台 UI 重构实现计划

> **状态：** 已确认，执行中
> **规范：** `docs/specs/UI.md` v2.0

**Goal:** 把前端从新拟物派重构为「蓝图控制台 + 黑白双主题」，允许调整布局与文案，保留全部功能。

**Architecture:** 单文件 `web/src/styles.css` 重写设计系统；`App.tsx` 承担主题 state 与外壳结构；页面组件只做结构与文案微调；主题持久化放在 `store.ts`。

**Tech Stack:** React 18 + TypeScript + Vite，纯 CSS。

---

### Task 1: 规范与历史标注
- 重写 `docs/specs/UI.md` 为蓝图双主题规范。
- 在 `docs/plans/2026-12-11-neumorphism-ui.md` 顶部标注 Superseded。

### Task 2: 主题持久化
- `web/src/store.ts` 增加 `Theme` 类型、`loadTheme()`、`saveTheme()`，key `agenttosbs:theme`。
- 初始化顺序：localStorage → `prefers-color-scheme` → dark。

### Task 3: 外壳重构
- `App.tsx`：theme state + 顶栏切换按钮（aria-label/aria-pressed），移除 `.light-source`。
- 侧栏改为图纸目录（SHEET INDEX），顶栏改为 `AGENTTOBS / SHEET 0x` + `WORKSPACE` + `LINK SSE`。

### Task 4: 设计系统重写
- `styles.css`：双主题 token、双层网格背景、线框面板 + L 形角标、按钮/输入/导航/顶栏、Chat/Settings/Sessions 全部组件、响应式与动效。
- 覆盖全部动态类与裸元素选择器；Sessions 改用 `grid-template-areas`。

### Task 5: 页面结构与文案
- Chat：`TODO_ICON` 改 `□/▶/✓`；标题栏加 RUN；欢迎页改 `AWAITING INPUT`；面板标题加英文小标。
- Sessions：面板加 `panel-sessions/panel-records/panel-memory/panel-user/panel-episodes` 类名。
- Settings：面板标题加英文小标，逻辑不变。

### Task 6: 字体
- `web/index.html` 增加 preconnect + Fraunces/Archivo/IBM Plex Mono link；移除 CSS `@import`。

### Task 7: 验证
- `python -m pytest -q`（45 项）、`npm run build --prefix web`。
- 启动服务，用 Playwright 截取 Dark/Light 三页与 900/600 窄屏；检查主题持久化、无溢出、对比度。
- 功能回归后提交并推送。

## 风险
- 动态类兜底、`archive-grid` 结构选择器、裸元素选择器、硬编码颜色、视口高度魔法数、`tsc` 严格模式、`dist` 需重建。
