# 视觉参考案例库（按需检索）

本 Skill 内置一套**视觉设计与动画技术参考案例库**，来源于开源项目 `doorlessai/explainer-video`（MIT），共 132 个案例。案例库是创作能力的扩展，而非创作能力的边界。

## 参考案例与创作能力扩展

**核心原则：学其方法，复用其技术，而不是复制其作品。**

- 根据创作需求，主动按需检索参考案例，学习其创意表达、视觉设计方法、**动画原理**、镜头语言及技术实现。
- 允许直接复用、改编、组合和扩展案例中的技术代码，并迁移至不同主题、场景和视觉风格。
- 参考案例不等于固定模板。应根据当前创作需求自主决定色彩、字体、构图、材质、元素造型、动画节奏及整体视觉风格，而非机械照搬案例的最终表现。
- 鼓励跨案例组合、技术迁移、举一反三及原创设计，允许创造超越现有案例的视觉效果。
- 参考案例库是创作能力的扩展，而非创作能力的边界。不得因案例库的内容限制视觉风格、表现形式或技术选型。
- 所有实际创作继续遵循 OpenFilm 原生规范，复用现有媒体服务及渲染能力。

案例库位于 Skill 根目录 `visual-cases/`：

- `INDEX.json`：统一轻量索引（132 条，一次只读它）。
- `cases/<slug>/STYLE.md`：该案例的视觉设计说明与逐秒分镜。
- `cases/<slug>/style.json`：案例原始结构化元数据。
- `cases/<slug>/demo/index.html`：案例的实际可运行源码（保留真实实现，不压缩为提示词）。
- `build_index.py`：索引再生成脚本；新增案例后重跑即可刷新 `INDEX.json`。

## 何时检索（自主决定）

在 **4.4 智能视觉决策** 阶段，根据视频主题、目标受众、叙事需求、视觉风格和实现难度，自行判断是否检索：

- 需要特定视觉风格或复杂动画、且自己没有把握时 → 检索。
- 用户已给出明确且简单的风格要求、或纯媒体剪辑、或案例库明显不适配 → 不检索，继续原有流程。
- 没有合适案例 → 不勉强套用，继续原有自主创作流程。

## 检索步骤（严格按需，禁止全量加载）

1. 读取轻量索引 `visual-cases/INDEX.json`，只看 `cases[]` 的 `id/name/description/videoTypes/visualStyle/animation/techniques/camera` 字段做匹配。
2. 选出 1～3 个最契合的候选 id。**不要**一次性读取全部 STYLE.md 或 demo 源码。
3. 仅对选中的候选，按 `detailPath` 读 `STYLE.md`（设计说明 + 分镜），需要借鉴具体画法或算法时再按 `codePath` 读 `demo/index.html` 源码。
4. 可跨案例组合、局部借鉴、原创改写或技术改编。借鉴后忘掉案例，按用户需求和 OpenFilm 规范完成创作。

检索是纯本地文件读取，不联网、不消耗额度、不加载原仓库引擎。

## 从案例到 OpenFilm 镜头（适配要点）

案例源码来自另一套运行时。**技术代码、算法与动效机制可以直接复用、改编、迁移；只有运行时入口需要适配。** 把案例的绘制/动画函数搬进 OpenFilm 镜头，按新主题重写造型与配色，不要机械照搬案例的最终画面。核心映射：

- **复用动效机制**（重点）：案例的价值在动画原理，不只是配色。按需移植其角色 rig 与镜头运动实现，例如：关节手臂 IK（shoulder→elbow→wrist 两段式、法线算肘弯、避免关节翻转）、独立相位眨眼、说话口型（高频×低频 sin 调制）、呼吸 `sin(3t+phase)`、身体倾斜、视线驱动、相机推拉摇移（group/local 变换）、粒子/纹理的确定性生成。把这些机制迁移到当前主题的角色或元素上，让画面"动起来"，而不是只做静态字卡淡入淡出。
- **入口**：案例 `stage.start((t, st) => { … })` 与宿主 rAF 循环 → 改写为 `window.film = { frame(t) { … } }`。把回调主体搬进 `frame(t)`，删除 `stage.start`、HUD（`player.js`）、自动播放循环。
- **画面只依赖 t**：同一 t 必须画出同一画面。保留案例里的 `createRng(seed)` 等确定性写法，**不要**引入 `Math.random()` / `Date.now()`。
- **舞台映射**：案例的 `st.W/st.H` 对应 OpenFilm 舞台尺寸；`st.safe` 对应安全区；`st.isPortrait` 对应 9:16；案例里 `st.drawText`/相机变换等自绘文字 API，用 OpenFilm 页面内的 DOM/Canvas 等价实现替代。
- **横竖屏**：案例多支持 16:9 与 9:16 双形态；改写时按目标比例重新布局，保留其构图与运动逻辑，注意安全区与字幕区。
- **资源与字体**：案例 import 的 `three`、`/core/runtime/*`、CDN 素材、特殊字体都不在 OpenFilm 环境内。不要为兼容案例捆绑第二套渲染引擎；优先用 OpenFilm 原生 Canvas / CSS / DOM 或项目内已有资源重写。若确需 WebGL/Three.js，用页面内可加载的方式引入，并遵循下方 WebGL 约束。
- **WebGL 约束（OpenFilm 官方规范）**：用 `preserveDrawingBuffer: true` 创建上下文；在 `frame` 的 Promise resolve 前用 `gl.readPixels` 读一个像素等待 GPU。重画面用 `frame(t, { sample, samples, preview })`，预览时少采样、正式时全采样并以 sample 号为种子。
- **声音与字幕**：页面不发声、不画字幕；声音是时间轴 audio clip，字幕是同名 VTT。案例里若有声音/字幕逻辑，一律剥离，交由 OpenFilm 时间轴处理。
- **时间轴接入**：改写后的代码镜头仍是一镜一页，通过 `film.html` 的 section + clip 剪接；图片/视频素材直接做原生 clip，不为它们写镜头页面。
- **性能**：优先保证 Studio 预览流畅；复杂粒子/shader 案例先降采样验证，再决定取舍。

自动化验收以 OpenFilm 官方 `film` 规范为准；若本机未安装 OpenFilm 包或规范不可读，不伪造规则、不联网拉规范，按 [performance.md](performance.md) 处理。

## 许可证与素材

案例库整体沿用 `doorlessai/explainer-video` 的 **MIT License**（版权见 `visual-cases/LICENSE-explainer-video.txt`），可商用、修改与分发，须保留声明。少数案例引用第三方地图/照片/数据，`INDEX.json` 的 `thirdPartyAssets` 字段与对应 `STYLE.md` 已逐条署名；实际使用这些素材时按署名保留出处与许可。`NOTICE.md` 有汇总声明。

## 扩展案例库

1. 在 `cases/` 下新建 `<slug>/`，放入 `style.json`、`STYLE.md`、`demo/index.html`。
2. 回到 `visual-cases/` 运行 `python build_index.py` 刷新 `INDEX.json`。
3. 遵守对应许可，补齐第三方素材署名。
