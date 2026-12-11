# AgentToBS UI 视觉规范（UI SPEC）

- 版本：v2.0 / 2026-12-11
- 风格：蓝图控制台（Blueprint Console）+ 黑白双主题
- 适用范围：`web/src/` 全部页面与组件
- 取代：v1.0 新拟物派规范（已确认不适合本智能体前端）

## 1. 设计定位

「工程图纸 + 任务控制台」：界面是观察智能体行为的仪表盘，而不是消费级产品。用网格、线框、编号、坐标与等宽数据表达工具链、计划执行和状态信号；不使用柔软阴影、胶囊卡片或彩色大面积填充。深色与浅色两套主题共享同一套蓝图语言，可手动切换并持久化。

## 2. 主题 token

| Token | Dark（默认跟随系统） | Light |
| --- | --- | --- |
| `--bg` | `#0b0c0e` | `#f5f5f2` |
| `--panel` | `#101216` | `#fbfbf8` |
| `--panel-2` | `#14171c` | `#f0f0ec` |
| `--line` | `#2a2f36` | `#c9cdc6` |
| `--line-strong` | `#3d454f` | `#9aa39a` |
| `--grid` | `rgba(190,210,235,.055)` | `rgba(40,60,80,.07)` |
| `--text` | `#d7dee6` | `#1d2329` |
| `--text-strong` | `#f0f4f8` | `#0d1116` |
| `--muted` | `#7e8a97` | `#68727a` |
| `--amber` | `#ffb454` | `#8a5a00` |
| `--teal` | `#4fd1c5` | `#0b6b62` |
| `--coral` | `#ff6f61` | `#b23a30` |
| `--selection` | `rgba(255,180,84,.22)` | `rgba(138,90,0,.18)` |

实现：`:root` 为 dark 默认，`html[data-theme='light']` 覆盖；`App.tsx` 写入 `document.documentElement.dataset.theme`。避免大面积纯黑/纯白。

## 3. 蓝图语言

- 背景：24px 细网格 + 120px 粗网格，低透明度，`background-attachment: fixed`。
- 面板：`1px solid var(--line)` 线框 + 左上/右下 L 形角标（伪元素），不使用阴影。
- 标题栏：编号（`RUN` / `A` / `B` / `SHEET 01`）+ 中文标题 + 英文小标 + 右侧计数。
- 按钮：透明底 + 1px 线框；hover 线框转琥珀、填充 6% 琥珀；`:active` 下移 1px；`primary` 是唯一实心按钮（琥珀底 + 近黑字）。
- 输入：`var(--bg)` 底 + 1px 线框；聚焦线框转琥珀并带 2px 外扩环。
- 信号灯：6px 方形点，on 青绿、warning 琥珀、error 珊瑚；带 1px 外圈。
- 消息：日志行结构，左侧 2px 角色色条（用户琥珀 / Agent 青绿），底部 1px 分隔线，不做气泡。
- 工具：编号 + 名称 + source 标签 + 参数块 + 结果块，全部等宽；running 左边框琥珀。
- 待办：方形 checkbox（`□ / ▶ / ✓`），in_progress 琥珀，completed 青绿。
- 动效：面板淡入上移 0.35s、光标闪烁、状态点呼吸；遵守 `prefers-reduced-motion`。

## 4. 排版

- 标题：`'Fraunces', 'Noto Serif SC', serif`（品牌、面板标题、欢迎语）
- 正文：`'Archivo', 'Noto Sans SC', 'PingFang SC', sans-serif`
- 数据/标签：`'IBM Plex Mono', 'JetBrains Mono', Consolas, monospace`
- 英文标注：9–10px、大写、字距 1.2–1.8px
- 正文行高 1.7；参数与日志行高 1.55

## 5. 布局

- 侧栏 216px：线框品牌方块、图纸目录（SHEET INDEX）、模型状态；760px 收窄为 64px 图标栏。
- 顶栏 56px：`AGENTTOBS / SHEET 0x`、`WORKSPACE ./AgentToBS`、`LINK SSE` 状态、主题切换按钮。
- Chat：`1fr + 340px` 双栏；右侧 A 计划 / B 工具 / C 子单元。
- Settings：两列网格，模型连接面板跨两列。
- Sessions：`grid-template-areas` 显式排布（sessions / records / memory / user / episodes），不再依赖 `nth-child`。

## 6. 主题切换

- 初始化顺序：`localStorage('agenttosbs:theme')` → `matchMedia('(prefers-color-scheme: light)')` → `dark`。
- 顶栏按钮显示当前主题（`DARK` / `LIGHT`），点击切换并写回 `localStorage`。
- 按钮必须有 `aria-label` 与 `aria-pressed`。

## 7. 验收

1. Dark / Light 两套主题均可完整渲染，切换后刷新保持。
2. 三页无横向滚动、无重叠；1440×900、900×900、600×900 检查通过。
3. 面板均为线框 + 角标，无阴影、无胶囊大圆角；按钮/输入状态符合第 3 节。
4. `python -m pytest -q` 45 项通过；`npm run build --prefix web` 成功。
5. 功能回归：SSE 聊天、工具时间线、会话切换/删除、设置保存、主题切换均正常。
