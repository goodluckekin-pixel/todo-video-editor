# 十五个艺术史时代快切 Showreel · STYLE

来源：huashu-motion 0.6.1 `examples/showcase`（MIT，原作者 alchaincyf / 花叔），其中 art-motion 引擎移植自 huashu-art-motion（MIT）。《Tea Across the Ages》用 14.36 秒带观众从史前岩画一路跑到 2026 年的线条画，全部画面由 Canvas 2D 代码绘制，无外部图片、无视频生成模型。

## 视觉设计

- 一只猫、一个女孩、一杯茶与年份牌贯穿 15 个时代：岩画 → 埃及 → 希腊 → 罗马 → 哥特 → 文艺复兴 → 印象派 → 后印象派 → 新艺术 → 立体主义 → 包豪斯 → 波普 → 8-bit → 光线追踪 → 2026。
- 每个时代有独立的笔触、纸张纹理、调色与线条语言（`vendor/art-motion/scenes/*.js`），但主角轮廓与位置保持稳定，跨风格切点仍能一眼认出「还是这只猫和这个女孩」。
- 转场不是简单淡入淡出：`vendor/art-motion/transitions.js` 按拍子把前一场的笔触/色块改写成后一场的材质，形成风格之间的连续变速。

## 时间轴与镜头语言

- 0.0–1.13s：片头标题 `TEA ACROSS THE AGES` 留在画面下方，镜头对准岩画里的猫与女孩。
- 1.13–13.0s：镜头按拍子逐时代推进，每个时代固定构图但改变笔法与色系；年份牌在右上角持续报时，给快切建立时间锚。
- 13.0–14.36s：进入 2026 手写收尾，猫从地面跃上桌面，署名与年份牌落定，动作有完整起势与落地。
- 镜头语言是「主体不动、世界换皮」的连续快切：靠角色识别度与年份牌维持连续性，靠笔触与材质切换制造密度，适合能力展示与「用 X 制作」片尾。

## 动作机制

- 核心是纯函数 `renderFrame(t)`：`OM.clock(tl, (t) => engine.renderFrame(t), DURATION)` 把 GSAP 暂停时间轴与绘制函数绑定，任意时刻跳转都只依赖 `t`；字体在 `boot()` 中异步预载，`window.__ready` 为真后才允许出帧。
- `eras.js` 定义各时代起止帧，`scenes/` 按场景族注册绘制函数，`lib/brush.js`、`post.js` 负责程序化笔触与胶片质感。
- `OM.region()` 为猫、女孩、年份牌、标题、署名注册可点选区域，便于在编辑器里指着画面改。
- `window.seekTo(t)` → `tl.time(t)` 完成确定性采样；已关闭片尾原作水印（许可文件完整保留）。

## 迁移到 OpenFilm

- 借鉴「一个贯穿角色 + 固定机位 + 按拍子换画风」的 Showreel 结构，以及 `transitions.js` 的材质改写式转场；按 OpenFilm 原生规范以 `frame(t)` 纯函数重绘，声音由时间轴 audio clip 承载。
- 原案例使用 22 款 OFL 展示/衬线字体，复刻时需保留字体与许可；只借鉴结构时可换成任意自有字体。
- 采样与预览要等 `window.READY === true`（字体与引擎 boot 完成）后再调用 `seekTo(t)`。

## 许可摘要

源码 MIT 授权（原作者 alchaincyf / 花叔）；art-motion 引擎 MIT 授权（见 `demo/vendor/art-motion/LICENSE` 与 `NOTICE.md`）；GSAP 3.14.2 使用 Standard no-charge License；22 款字体为 SIL OFL 1.1（`demo/assets/fonts/OFL.txt` 与 `LICENSES.md`）。
