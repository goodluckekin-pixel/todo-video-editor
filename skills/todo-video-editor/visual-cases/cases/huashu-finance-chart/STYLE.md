# 经济学人式财经图表 · STYLE

来源：huashu-motion 0.6.1 `templates/finance-chart`（MIT，原作者 alchaincyf / 花叔）；底层 `runtime/clip` 语法引擎移植自 huashu-art-motion（MIT）。模板变量占位符已固化为可直接运行的示例数据（虚构营收 16.68 → 130.5，七倍增长）。

## 视觉设计

- 白底 `#FFFFFF`、墨黑 `#0C0C0C`、冷灰网格 `rgba(12,12,12,0.13)`、主蓝 `#006BA2`、淡灰蓝 `#C6D2D8`；K 线默认红涨 `#E3120B` / 绿跌 `#1B9E5A`，符合 A 股习惯（如需美股配色设 `upDown: 'us'`）。
- 信息克制：坐标轴与刻度先立，数据后长，最后只标注一个结论（「7.8 倍」及算式 `130.5 ÷ 16.7`）；左下角来源、右下角「示意数据」角标始终在场，数字与来源诚实可核验。
- 柱状图 / 折线图 / K 线由同一份 `series` JSON 驱动，切换 `chart` 即换形态，不需要重写镜头。

## 时间轴与镜头语言

- 0.0s：标题与指标单位先出，镜头静止，确立版式与阅读顺序。
- 1.2s：坐标系、刻度与横轴标签依次淡入；随后数据从零长出，每根柱子按节奏错峰升起。
- 4.4s：高亮标注落在最后一根柱子上，大字「7.8 倍」与算式出现，其余柱子退为淡灰，视线被单一结论锁住。
- 镜头语言是「先框架、后证据、再结论」的克制推进，没有花哨运镜；动画只决定信息出现的次序，不改变数值含义。

## 动作机制

- `CLIP.mount` 把 `#clip-spec` 的 `cues` 编译进 GSAP `paused timeline`；`t3_finance_chart` grammar 负责 Canvas 2D 绘制、刻度计算、柱/线/K 线生长与标注弹窗。
- `cues` 支持 `at` 秒数与 `word` 词级锚点（本离线案例使用秒数）；`pace` 可整体缩放节奏。
- `window.seekTo(t)` → `tl.time(t)`，纯时间驱动，同一 `t` 输出同一帧；`CLIP.problem()` 会在画面上直接提示非法 JSON 或越界标注索引。

## 迁移到 OpenFilm

- 借用「版式→坐标→数据→单标注」的分镜结构与 `t3_finance_chart` 的刻度/标注算法；按 OpenFilm 原生规范用 `frame(t)` 纯函数重绘，声音与字幕走时间轴。
- 真实数据须替换 `source` 并移除「示意数据」角标；虚构数据必须保留角标。
- 静态图表可拆为 1 个代码镜头；若整片只有图表，注意按每 3–4 秒提供新的视觉事件（局部放大、换指标、单根高亮），避免变成一页 PPT。

## 许可摘要

源码 MIT 授权（原作者 alchaincyf / 花叔）；`runtime/clip` 源自 huashu-art-motion（MIT，见 `demo/vendor/clip/LICENSE` 与 `NOTICE.md`）；GSAP 3.14.2 使用 Standard no-charge License；Noto Sans SC、Roboto Condensed 字体为 SIL OFL 1.1。
