# 运动语言与片型速查（源自 huashu-motion）

来源：`alchaincyf/huashu-motion` 0.6.1 `skills/huashu-motion/references/library/`（MIT，原作者 alchaincyf / 花叔）。本文件为中文整合速查，完整原文（20 个语言文件、`formats.md`、`techniques.md`、`product-fit.md`）见原仓库。选风格时配合[视觉参考案例库](visual-cases.md)使用：**先定运动语言，再检索对应案例学技术**；实际制作仍遵循本机 OpenFilm 原生规范。

## 一、20 种运动语言（表达什么 → 适合什么）

| 语言 | 它在说什么 | 典型适用 | 对应案例库方向 |
|---|---|---|---|
| `cursor-demo` | 它真的能用，这是怎么操作的 | 功能演示、SaaS、AI 应用 | `cli-terminal-launch`、`saas-spatial-tour` |
| `continuous-morph` | 一个精心打磨的连续系统 | 消费级 App、UI 特性、循环 | `liquid-glass-manifesto`、`spatial-command-k` |
| `card-montage` | 一步步、都是真实产出 | 小团队产品宣传、消费应用 | `bento-keynote`、`before-after-ux-slider` |
| `kinetic-type` | 有立场的主张 | 口号、列表、钩子、收尾 | `kinetic-stomp-drums`、`swiss-kinetic` |
| `modular-grid` | 精密、工程化 | 开发工具、基础设施、金融规格 | `system-arch-iso`、`tool-stack-blueprint` |
| `data-story` | 这里有证据 | 指标、财报、里程碑 | `huashu-finance-chart`、`stat-chart-race` |
| `mechanism` | 为什么它会工作 | AI/ML、算法、科学原理 | `algorithm-manim-canvas`、`llm-transformer-3d` |
| `system-diagram` | 各部分如何连接 | 基础设施、Agent、流水线 | `agent-swarm-orch`、`ai-automation-pipeline` |
| `flat-world` | 惊奇与尺度感 | 科普、健康、教育 | `kurzgesagt-cosmos`、`infographics-flat-motion` |
| `editorial-collage` | 这是真的，看这一行 | 新闻、评论、案例拆解 | `vox-halftone`、`magnates-corkboard` |
| `hand-drawn` | 人在现场把思路讲出来 | 教学、亲和品牌、批注 | `pharma-moa-whiteboard`、`structural-load-sketch` |
| `character` | 情绪与个性 | 故事、消费品牌、拟人化 Agent | `casually-minimal-doodle`、`desktop-stickman-studio` |
| `3d-object` | 可触摸、高级感 | 硬件、Logo、设备、界面入空间 | `macbook-3d-showcase`、`iphone-spatial-reel` |
| `generative-field` | 智能与氛围 | 模型发布、音乐、循环 | `quantum-fluid-shader`、`evolution-agent-blobs` |
| `liquid-glass` | 消费级高级质感 | iOS 应用、影音 | `liquid-glass-manifesto`、`saas-spatial-tour` |
| `photo-led` | 真实世界 | 旅行、美食、时尚、广告 | 需外部实拍素材，按时间轴 clip 接入 |
| `showreel` | 广度与掌控力 | 能力展示、「用 X 制作」 | `huashu-art-showreel`、`year-wrapped-recap` |
| `retro-digital` | 文化感与锋芒 | 开发者文化、游戏、CLI | `cyberpunk-glitch`、`cli-terminal-launch` |
| `art-styles` | 文化趣味与意外感 | 展示片、反常规方向 | `huashu-art-showreel`、`teded-editorial-cutout` |
| `talking-head` | 背后是一个真人 | 创始人、创作者、口播 | `huashu-talking-head` |

## 二、按「信息形状 × 产品气质」选型

| 信息形状 | 精密/技术 | 冷静/高级 | 活泼/有能量 | 有人情味 |
|---|---|---|---|---|
| 主张 Claim | kinetic-type · modular-grid | 3d-object · generative-field | kinetic-type（砸入）· showreel | hand-drawn · character |
| 流程 Workflow | cursor-demo · system-diagram | continuous-morph · card-montage | continuous-morph · cursor-demo | talking-head · hand-drawn 批注 |
| 原理 Mechanism | mechanism · system-diagram | mechanism · 3d-object | flat-world · character | hand-drawn · flat-world |
| 证据 Evidence | data-story · modular-grid | data-story · editorial-collage | data-story（加粗）· kinetic-type | data-story · talking-head |
| 列表 List | modular-grid · continuous-morph | card-montage · continuous-morph | continuous-morph · card-montage | card-montage · hand-drawn |
| 转变 Transformation | continuous-morph · data-story | continuous-morph · photo-led | continuous-morph · character | photo-led · hand-drawn |
| 故事 Story | system-diagram · talking-head | photo-led · talking-head | character · art-styles | talking-head · character |
| 展示 Showcase | 一个深做透的物件 · showreel | 一个深做透的物件 · 克制 showreel | showreel · art-styles | art-styles · 产品自己演示自己 |

可在一支片子里切换语言，但切换必须有意义（如 `character` 开场讲痛点 → `cursor-demo` 讲产品 → `kinetic-type` 收尾主张），并用配色、一个形状或光标作为贯穿线；30 秒内最多三种，再多就读不成一支片。

## 三、18 种片型结构（时长与骨架）

`Launch sting` 6–15s · `Launch film` 30–90s · `Feature demo` 10–45s · `Explainer` 30–180s · `Data story` 15–60s · `Kinetic manifesto` 8–30s · `Logo reveal / end card` 3–6s · `Showreel` 10–20s · `Social hook / ad` 6–20s（9:16）· `Resource list loop` 8–25s · `Prompt reel / gallery` 12–35s · `Game trailer` 30–60s · `Loop` 4–12s · `Talking-head package` 任意长度 · `Step promo` 15–30s · `Tutorial / walkthrough` 30s–5min · `Recap / milestone` 15–45s · `Before / after` 6–20s。具体节拍模板见原仓库 `library/formats.md`。

## 四、避开「AI 味」的千篇一律

原仓库对 2026 年 9–10 月大量 AI 生成片的实测结论：暖白/近黑底 + 单一橙红或荧光绿强调 + 巨大 Grotesk 字 + 等宽小标签 + 一秒一个模块 + 一个圆点开场，已经变成新的「公司模板」。换字体救不了同质化，因为套路本身相同。

**执行要求**：选定运动语言后，用一句话写清本片与上述套路的差异（或确认品牌本身就是这个样子）；颜色从产品真实界面、外壳、实拍光与品牌色中取，不从形容词里编；实测的 21 支发布片里，"故事"都由真人出镜讲，而"展示"靠一个深做透的物件而非廉价快切堆砌。
