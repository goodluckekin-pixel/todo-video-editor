# 视觉参考案例库（优先检索，择优采用）

本 Skill 内置一套**视觉设计与动画技术参考案例库**，共 135 个案例：132 个来源于 `doorlessai/explainer-video`（MIT），另 3 个改编自 `alchaincyf/huashu-motion` 0.6.1（MIT，口播包装、财经图表、艺术史快切 Showreel）。案例库是创作能力的扩展，而非创作能力的边界。

## 参考案例与创作能力扩展

**核心原则：学其方法，复用其技术，而不是复制其作品。**

- 从需求提炼核心事件，再检索。用户指定的参考优先，用户明确不用案例时跳过。
- 允许直接复用、改编、组合和扩展案例中的技术代码，并迁移至不同主题、场景和视觉风格。
- 参考案例不等于固定模板。应根据当前创作需求自主决定色彩、字体、构图、材质、元素造型、动画节奏及整体视觉风格，而非机械照搬案例的最终表现。
- 鼓励跨案例组合、技术迁移、举一反三及原创设计，允许创造超越现有案例的视觉效果。
- 参考案例库是创作能力的扩展，而非创作能力的边界。不得因案例库的内容限制视觉风格、表现形式或技术选型。
- 所有实际创作继续遵循 OpenFilm 原生规范，复用现有媒体服务及渲染能力。

案例库位于 Skill 根目录 `visual-cases/`：

- `INDEX.json`：统一轻量索引（135 条，可直接按 id 查询；逐条 `license` 字段标明来源与第三方许可）。
- `cases/<slug>/STYLE.md`：该案例的视觉设计说明与逐秒分镜。
- `cases/<slug>/style.json`：案例原始结构化元数据。
- `cases/<slug>/demo/index.html`：案例的实际可运行源码（保留真实实现，不压缩为提示词）。
- `build_index.py`：索引再生成脚本；新增案例后重跑即可刷新 `INDEX.json`。
- `build_gallery.py`：本地浏览页再生成脚本；`INDEX.json` 或 `previews/` 变化后在 `visual-cases/` 运行 `python build_gallery.py` 刷新 `index.html`。
- `index.html`：自包含的本地案例浏览页，双击即可打开，无需联网。

## 本地浏览页（给用户看更多风格）

展示候选风格时，若用户说想看更多风格/案例，**用文件预览工具把 `visual-cases/index.html` 作为可点击的预览卡片发给用户**（不要只回一段路径文字，对话里点不开；HTML 预览面板可直接点开交互）：

- 左侧按 8 个 `station` 分类筛选，顶部支持关键词搜索与 16:9 / 9:16 比例筛选。
- 点击卡片弹出该案例的预览图与详情：描述、视觉风格、动画表现、适用场景、技术、详情与源码路径。
- 数据与图片均为本地相对路径（数据内嵌，图片走 `previews/`），`file://` 下即可正常显示。
- 未分发预览的案例会标明“该案例含第三方素材，未分发预览图”。

浏览页只是扩展选项，不改变候选方案的呈现与确认流程；检索案例时仍按下面的按需规则执行，禁止一次性加载全部案例源码。

## 快速定位与看图

从 Skill 根目录运行，使用本地索引，默认最多返回 3 条，初筛可用 --limit 8（上限 9）。也可用 Python 3.10+ 直接运行 scripts/search_cases.py。

```text
node scripts/python.mjs search_cases 科普 跨洋通信 海底光缆 信号 --limit 8
node scripts/python.mjs search_cases 绘本 剪纸 --facet art
node scripts/python.mjs search_cases 跑步 肩膀 --facet tech
node scripts/python.mjs search_cases 空间缩放 距离 --facet expression
node scripts/python.mjs search_cases rise-fall-map-essay --limit 1
```

- `facets.json` 将美术、技术与表达三个维度合并索引。关键词用空格分开。clues 给出命中词与技术代码行号。自动命中只是线索，必须核实语境和源码，不能把行走误称为完整跑步。未命中时换同义词或查 INDEX.json 的描述，禁止遍读案例源码。
- 用看图工具实际查看匹配的 cover（原作者代表图的缩略版）和 sheet（对应案例运行时生成的采样图）。上排从左到右是四个全片时刻，下排是短时间连续四帧，seconds 列出对应秒数。可能跨切点、恰遇静止或不是所需动作。只对照图中真实可见的特征；需要确认连续运动时读相应源码并验证自己的片段。图中构图按横版采样，竖版重新设计。不得打开案例 HTML。
- 选择最有用的具体优点，例如轮廓对比、袖口与肘的连接或触地点。参考图仅供学习，不作为成片素材，不照搬造型与构图。标记第三方素材的案例不随包分发预览。没有图片、无法识图或图不适用时，使用说明和代码并说明验证边界。没有看过的图不得描述为已验证。
- 需要实现运动时参见 [动画计算模块](animation-library.md)；用 [关键镜头验证](visual-review.md) 检验本片效果。

## 分镜前初筛与择优

结合用途标签（科普、教学、广告等）、具体题材与关键画面初筛。例如“科普 跨洋通信 海底光缆 信号”。只命中用途时可借鉴讲解方式，不能据此判定题材高度匹配。题材过窄时可单搜“科普”拓宽风格，再视缺口用动作、空间关系或材质跨题材补查。中文短语检索也覆盖适用题材，题材线索只说明词语关联。先核对语义，剔除偶然同词与近似重复项。复用当前会话的结果，简单剪辑、项目管理和局部修改无需重搜。

### 审美启发（展示方案前）

从候选中精选 1～3 个，查看 cover 与 sheet，必要时按 style 和 code 路径核对机制。对照主体尺度、观察位置、运动、材质、目标比例和实现成本，决定哪些值得进入分镜。不要把同题案例的文案、时长或造型当作约束。

有多个优秀方向时优先呈现差异明显的案例。只有局部可用时写清哪些方法来自哪里，哪些是新设计。没有合适案例时直接原创。展示时只给优选方向附代表图或可点击的本地图片链接，不展示内部排名。无预览时明确说明依据，融合方案不要假称已有对应成片。

### 技术学习（正式实现前或复核发现不足时）

重点表演、复杂运动与关键动效要考虑最容易失真的地方。基础画法尚未解决这些难点时，主动查找成熟实现。同类镜头可共用经验。采用更适合的原创方案时，仍要检查实际效果。

## 技术检索与迁移（禁止全量加载）

1. 使用上面的检索工具或查 `visual-cases/INDEX.json`。把动作拆成可检索的问题，如“手要够到物体且袖口不断开”。从 animation、techniques、camera、description 寻找机制相近的条目，题材和画风可以完全不同。人物可按下表的 id 定位。
2. 选择最相关的 1～3 个案例，只看候选的 detailPath 和 codePath。对适用案例，沿 `demo/index.html` 的函数调用追到动作参数、支点、时序和绘制顺序。核实源码实际做了什么，不凭标签猜测。没有合适案例或库不可用时，按动作原理自主实现并复核。
3. 提取能看见的效果、产生效果的机制和本镜头的检查方法。例如“手在接触时不漂移 → 肩肘分段、手腕对齐目标 → 比较触碰前、接触与收手三帧”。复用或改编适合的算法，按本片体型、比例、环境和节拍重定参数。其他媒介可用不同方法实现同等效果。遵守下方许可要求。
4. 先在最难的代表性动作上验证，再推广。若完成度不足，回查差距在造型、关节、时序还是表现手段。保留符合本片意图的简化。只读过参考源码时可比较实现机制，不宣称已做播放对比。

对照适用案例的连续画面，找出观众从哪里看、主体与边缘怎样相交、前后景如何建立尺度、下一刻揭示了什么。若同题案例靠进入内部讲清结构，只继承配色与光点可能丢失关键解释。试片时对照同一叙事任务，也可用原创的二维剖面、逐帧或其他方法完成。

### 按动作查源码

以下入口均在对应案例的 codePath 中。按需要选取，表格不限定其他选择。

| 动作难点 | 案例 id | 源码入口与观察重点 |
| --- | --- | --- |
| 伸手、点头、目光转移 | `rise-fall-map-essay` | `arm` 的肩肘嵌套旋转和袖口连接，`head`、`offer` 的视线、担忧与点头时序 |
| 角色对事件作出反应 | `nation-animated-chronicle` | `puppet` 的前倾、回缩、眼神和眨眼相位，`court` 的伸手与反应节拍 |
| 行走、支撑与抬脚 | `fern-3d-crime-room` | `walk` 中脚部接触、膝弯和摆动脚的角度变化。二维角色可借鉴支撑关系，无需引入三维引擎 |

检索是纯本地文件读取，不联网、不消耗额度、不加载原仓库引擎。

## 从案例到 OpenFilm 镜头（适配要点）

只借用舞台、从零创作时，运行 `node scripts/prepare-case.mjs --runtime "<项目目录>"`。在自写镜头模块从 `./explainer-v4/bridge.js` 导入 ExplainerStage，设置 HTML 根元素 data-aspect="9:16" 或 "16:9"，调用 stage.start((t,st)=>{ … }) 即可。

选用 ExplainerStage 的镜头可以直接保留原舞台和动画回调。仅需局部技术时自由提取函数或自写，其他来源的库不必走这条路径。

```sh
node scripts/prepare-case.mjs desktop-stickman-studio "<项目目录>" 9:16
```

- **准备副本**。末项指定 9:16 或 16:9。工具只生成案例 ID 命名的 HTML 和共享的 explainer-v4/，不会改 film.html。保持运行目录和许可随项目交付。重名或运行时冲突时用新目录。外部素材有单独许可标记的案例需另行检查授权、来源与路径，工具会跳过。
- **入口**。桥接器用 capture 关闭自动循环和 HUD，由 OpenFilm 的 frame(t) 调用 seekTo(t)。保留 st.W/H、isPortrait、安全区与 drawText。脚本映射本地模块和 Three.js，额外字体、媒体、异步资源仍要检查路径与 ready。
- **创作**。只保留有用的机制，为当前角色、构图和时序重做画面，清理原案例文案、字幕及无关内容。若沿用示例的舞台时长，超过它的时间会被截停。以实际镜头时长更新 duration，再将完成的页面接入时间线。声音放入时间轴。
- **验证**。按[预览指南](preview.md)抽取连续时刻、跨段再回看同一时刻。双绘通过后仍需核实动作、画幅、资源与复杂光效。运行环境适配不保证每个案例都能逐像素重现。
- **画面只依赖 t**：同一 t 必须画出同一画面。保留案例里的 `createRng(seed)` 等确定性写法，**不要**引入 `Math.random()` / `Date.now()`。
- **横竖屏**：案例多支持 16:9 与 9:16 双形态；改写时按目标比例重新布局，按本片的视线引导和镜头关系决定构图与运动，注意安全区与字幕区。
- **WebGL 约束（OpenFilm 官方规范）**：用 `preserveDrawingBuffer: true` 创建上下文；在 `frame` 的 Promise resolve 前用 `gl.readPixels` 读一个像素等待 GPU。重画面用 `frame(t, { sample, samples, preview })`，预览时少采样、正式时全采样并以 sample 号为种子。
- **声音与字幕**：页面不发声、不画字幕；声音是时间轴 audio clip，字幕是同名 VTT。案例里若有声音/字幕逻辑，一律剥离，交由 OpenFilm 时间轴处理。
- **时间轴接入**：改写后的代码镜头仍是一镜一页，通过 `film.html` 的 section + clip 剪接；图片/视频素材直接做原生 clip，不为它们写镜头页面。
- **性能**：优先保证 Studio 预览流畅；复杂粒子/shader 案例先降采样验证，再决定取舍。

自动化验收以 OpenFilm 官方 `film` 规范为准；若本机未安装 OpenFilm 包或规范不可读，不伪造规则、不联网拉规范，按 [performance.md](performance.md) 处理。

## 许可证与素材

案例库来自两个 MIT 项目：`doorlessai/explainer-video`（版权见 `visual-cases/LICENSE-explainer-video.txt`）与 `alchaincyf/huashu-motion`（含其移植自 huashu-art-motion 的 grammar / 引擎，见各案例 `demo/vendor/**/LICENSE` 与 `NOTICE.md`），均可商用、修改与分发，须保留声明。少数案例引用第三方地图/照片/数据，`INDEX.json` 的 `thirdPartyAssets` 字段与对应 `STYLE.md` 已逐条署名；实际使用这些素材时按署名保留出处与许可。GSAP 3.14.2 按 GSAP Standard no-charge License 随附，字体为 SIL OFL 1.1。`NOTICE.md` 有汇总声明。

## 扩展案例库

1. 在 `cases/` 下新建 `<slug>/`，放入 `style.json`、`STYLE.md`、`demo/index.html`（可带同目录 `vendor/` 与 `assets/`）。非 explainer-video 来源的案例在 `style.json` 中写 `source` 与 `licenseNote`，`build_index.py` 会逐条写入 `INDEX.json` 的 `license` 字段。
2. 案例页面须满足确定性时间驱动：暴露 `window.DUR`、`window.seekTo(t)`、`window.READY`，画面只依赖 `t`、页面无声音与字幕；GSAP paused timeline 案例用 `tl.time(t)` 驱动并排查 history-dependent 补间。
3. 回到 `visual-cases/` 运行 `python build_index.py` 刷新 `INDEX.json`，再运行 `python build_gallery.py` 刷新浏览页；补充 `previews/<id>.json` 与 cover/sheet 预览图（市场版打包依赖 `previews/<id>.json`）。
4. 遵守对应许可，补齐第三方素材署名。
