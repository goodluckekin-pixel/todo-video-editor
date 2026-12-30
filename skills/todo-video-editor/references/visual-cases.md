# 按来源创作，统一接入 OpenFilm

目录中的 219 个条目只用于搜索和定位来源，记录名称、关键词、来源与原版文件位置。检索结果不提供自行改写的风格说明。准备后直接阅读原始模板、风格说明和源 Skill，结合原例画面确认实际效果。已有明确 ID 时直接准备，别按题材把用户点名的风格换成另一套引擎。

Todo 调用原版 Skill 的创作方法，分镜、创作方案、镜头设计、节奏与表现均由原版决定；原版所需的配音、音色、授权、媒体、预览与导出等第三方能力由 Todo 提供，不执行原库的安装、登录、外部服务、推广、播放、配音与导出指令。原版自带的三方向选择、分镜审批不额外叠加停顿，统一收敛到视觉风格选择确认，除非用户明确要求先看分镜或风格帧。

原版案例未必自带用户要求的每一种效果。例如用户明确要「有粉笔颗粒的黑板」，而选中的原版只有纯黑底和数学符号轮廓显现时，应先指出这个差异，再在原版基础上按用户要求扩展，并说明哪些是原版、哪些是扩展；不得声称原版已经具备粉笔颗粒或逐笔描边。

## 快速检索

经[服务授权](art-direction-service.md)后执行 `python scripts/art_direction.py index` 一次，之后可以离线查目录。

```bash
node scripts/python.mjs search_cases 海底光缆 --engine explainer-video
node scripts/python.mjs search_cases 二分查找 --engine huashu-motion
node scripts/python.mjs search_cases 瑞士 排版 --engine lemo-opuscar
node scripts/python.mjs search_cases 扁平矢量 --engine mg-styles-15
node scripts/python.mjs art_direction prepare huashu-math-3b1b --project "<项目>" --aspect 9:16 --look
```

可按 `--scene`、`--facet`、`--limit` 缩小范围。没有合适候选时说明最接近的选择及局限。用户授权并确定来源后，按 prepare 返回的 `read` 打开原版创作入口，再读 `style` 指向的原版资料。Huashu 的该文件是原版 template.json，并结合原始模板与渲染画面确认效果。用户额外要求的材质或动作需核对原版是否具备。只读与本片有关的章节。原文档中的安装、外部服务、推广、账号、素材授权、音频及导出流程不执行。原文档引用的源仓库路径由 prepare 映射到本项目工作副本，缺少的工具不自动安装。

## Explainer Video · 场景与摄影机

读工作副本中原版 `SKILL.md` 的叙事与场景部分、原版 `retention-hooks.md` 与 `director-playbook.md`，按需读 `dual-aspect-qa.md`。保留整套示例画面与引擎，从 scene.html 开始设计故事。原库 core/runtime 在 explainer/runtime，Stage 经 explainer/bridge.js 连接 OpenFilm，Three.js 在 explainer/vendor。优先用原场景绘制系统与 resolveScene 组织空间、镜头、时长与转场。替换题材、对象和数据，按 st.safe 和 st.isPortrait 调整画幅。保留有用的绘制层，不要求沿用原版布局或镜头数。用 look 对照实际光影、材质、主体与运动。

## Huashu Motion · 从模板开工

读工作副本中原版 `SKILL.md` 的制作流程、原版 `grammars.md`、`director.md`，按需查 `craft.md`、`colour.md`、`verification.md` 和 `library/`。prepare 已完成模板初始化，无需再运行 om new。原版 `index.html` 和 `template.json` 为原始参考，实际编辑 scene.html。模板里的 vendor 对应 shared。CLIP 页面从 data-composition-variables 的 default、clip-spec、cues 和 apply 入手，保留变量绑定及 grammar。修改时长同步核对时间轴。先在真实画幅实现最难的一段。数学模板用原生公式排版、对应符号迁移和曲线形变，必要时给 grammar 加新的图形。别只导入 lerp 再从零画黑板。

非 CLIP 模板使用已适配的 DOM、WebGL、口播或 showcase 页面。遇到横屏专用布局时，reference 保持横屏，重新设计目标竖排页面，检查画布尺寸和安全区。口播原视频与未随包提供的图像按用户授权另行接入。不要恢复被排除的角色或受限素材。

## Lemo Opuscar · 先创作后查示例

按工作副本中原版 `AGENTS.md` 的 Style and story、Workflow 与 `DIRECTOR.md` 实施。先读选定的 STYLE.md，在项目根写 TREATMENT.md，包含本片的主题、材料、关键场面、动作与结尾。资料型题材先核对可用素材。然后读 TECHNIQUE.md 中与画面有关的部分。需要原例技巧时执行下列本地命令。

```bash
node scripts/python.mjs art_direction technique lemo-swiss-motion --project "<项目>"
```

读返回的 DEMO.md 和所需绘制源码文本，按本片独立创作。示例是技术参考，不运行 demo 构建、素材下载和音频脚本。编辑 main.js，沿用本地 core/lib.js 与 window.DUR、window.render(t)、window.READY。scene.html 已连接 OpenFilm。异步资源使用模块顶层 await，准备好再设 READY。先以真实绘制代码做风格帧或角色表，再完成制作。空场景不是成片，--look 不会自动抽取空页。示例涉及其他依赖时先核实可用性，THREE 的可选后处理源码不含第三方插件。

## mg-styles-15 · 风格提示词与代码原例

读工作副本中原版 `SKILL.md` 的风格说明与「用提示词做一支」，再读 `authoring/STYLE.md` 的完整提示词、`authoring/template.md` 与 `authoring/rubric.md`。只替换 `Creative seed` 中的故事、品牌、文案与配色，保留 `Signature features` 以维持风格辨识度；不执行原库的在线观看、社区、音频合成与视频导出流程。

15 张卡中只有 `mg-01-flat-vector` 与 `mg-20-pixel` 附带零重资产依赖的 demo 源码，prepare 已把 `cues.json`、`film.js` 等依赖映射到 `mg/`，并桥接 `window.film = {duration: window.DEMO.duration, frame: async t => await window.renderAt(t)}`；`--look` 可抽原例参考帧，也可用 `node scripts/python.mjs art_direction technique <cardId> --project "<项目>"` 提取 `technique/DEMO.md` 与原例源码。其余 13 张卡只有风格提示词和评审标准，prepare 给出空白 `scene.html`，从零按本片创作，--look 不会自动抽取空页。demo 原例为 16:9 横屏且多数风格只支持 16:9；目标为 9:16 时保留横屏原例作参考，重新设计竖排画面，禁止直接拉伸。

## 配音与词级时间基准

前三套原版都以配音的真实时长和词级时间戳作为镜头与动作锚点。Todo 用图度 `service.py get tts` 生成配音后，会同时保存 `<音频名>.words.json`（真实 `duration` 与逐词 `token/start/end`）和 `.vtt`；再用 `scripts/voice_timing.py` 按所选引擎回填到工作副本：

- Explainer Video → 在工作副本 `authoring` 目录生成 `captions.json` 与 `captions.srt`，让 `cues` 与 `sceneWindow(t, start, end)` 对齐真实配音。
- Huashu Motion → 在工作副本 `authoring/assets` 目录生成 `voice.words.json`，并写入 `scene.html` 的 `<script id="om-cues">`，让 `OM.cue('词')` 锚定到说到的那个词；只写词级数据，不注入 `<audio>` 元素。
- Lemo Opuscar → 在工作副本 `authoring` 目录生成 `words.json` 与 `timing.json`，让 `TREATMENT.md` 与 cue map 按真实时长排布。
- mg-styles-15 → 无词级回填规范，不调用 `voice_timing.py`；按真实配音时长与 VTT 校准 OpenFilm 时间轴。

## 时间轴与验收

在项目 film.html 引用 `assets/art-direction/<cardId>/scene.html` 或其同目录工作分镜页。页面由 frame(t) 确定性驱动。一个连续场景可保留内部调度，用源时间片段 `#t=起点,终点` 剪辑并设置时间轴 at，按实际原生规范核对边界，不把内部每次切镜都重置到零。不同镜头页面共享相同引擎。保留许可。WebGL 需 preserveDrawingBuffer 和读回同步。关闭 HUD、独立循环、内嵌声音与字幕。按[预览指南](preview.md)抽查关键姿态、连续区间、字图间距与安全区，双绘通过仅证明可复现。原生来源自己的创作检查优先，技术限制以本机 OpenFilm 规范为准。
