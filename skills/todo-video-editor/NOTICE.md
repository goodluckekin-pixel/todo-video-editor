# 授权与引用 / Attribution

> 本 Skill 不分发案例库、风格索引、截图、字体与关键实现源码；下文提到的 `visual-cases/`、`style-grammars/`、`mg-styles/`、`visual-cases/cases/`、`visual-cases/shared/`、`style-grammars/styles/`、`mg-styles/styles/`、`native/mg-styles-15/` 均存放在 Todo Studio 后端示例库 `backend/art-direction-library/`。轻量目录 JSON 与所选来源的原版风格说明、模板、创作指南和运行时通过 `scripts/art_direction.py` 经授权访问 `/api/v1/art-direction/*` 按需获取；目录缓存写入本机 `~/.openfilm/art-direction-index.json`，凭据不随包分发。

本 skill（todo-video-editor）在创作规范和运行时上依赖 **OpenFilm** 项目，特此声明。

## 引用了 OpenFilm

- **创作规范**：本 skill 要求“做/改画面前先通过 `python scripts/service.py skill film` 读取当前本机 OpenFilm 的官方规范”，遵循其自定义代码镜头的 `frame(t)` 纯函数、一镜一页、页面无声音，以及图片、视频等素材以原生 clip 接入时间轴的官方约定。
- **运行时**：预览、抽帧（look）、渲染（render）均调用本机 `openfilm` CLI；登录凭据写入 OpenFilm 的 `providers.json`。
- **不修改源码**：本 skill 不修改、不捆绑、不重新分发 OpenFilm 的源代码，只在其之上提供预设的图度线上素材服务与自动化脚本。

## OpenFilm 的授权

OpenFilm 项目采用 **MIT License**，版权与许可声明原文保留如下：

```
MIT License

Copyright (c) 2026 OpenFilm contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

完整许可见 OpenFilm 仓库的 LICENSE：https://github.com/openfilm/openfilm

## 商标

“OpenFilm”是 OpenFilm 项目的名称与商标。本 skill 名为 **todo-video-editor**，由 todo / 图度提供，并非 OpenFilm 官方产品，也不表示获得 OpenFilm 项目的背书。本 skill 仅说明其与 OpenFilm 的兼容与依赖关系。

## 引用了 explainer-video（视觉参考案例库）

本 Skill 的后端示例库 `visual-cases/` 包含来源于 **doorlessai/explainer-video** 的视觉设计与动画技术参考案例，仅用于拓展视觉决策与镜头规划思路，不注册为独立 Skill，不引入其导演、配音、媒体或渲染引擎。本 Skill 不修改、不捆绑该项目的运行时代码，只保留每个案例的设计说明、原始元数据与可运行的 demo 源码作为参考，并按 OpenFilm 原生规范改写使用。

explainer-video 采用 **MIT License**，版权与许可声明原文保留在后端示例库 `visual-cases/LICENSE-explainer-video.txt`：

```
MIT License

Copyright (c) 2026 Crazy Mei (@CrazyKaomei / github.com/kaomei)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

少数案例引用第三方地图、照片或数据，其出处与许可（如 CC BY 4.0 / CC BY 2.0）已在后端对应案例 `STYLE.md` 与 `visual-cases/INDEX.json` 的 `thirdPartyAssets` 字段逐条署名；实际使用时应保留原始署名与许可。

## 本 skill 自身的授权

本 skill 自身的脚本与文档采用 MIT License（见发布包根目录 `LICENSE` 文件）。

## 引用了 huashu-motion（视觉参考案例与方法文档）

本 Skill 的后端示例库 `visual-cases/` 收录了 13 个改编自 **alchaincyf/huashu-motion** 0.6.1 的案例（12 个模板 grammar：`huashu-blank`、`huashu-keynote-ui`、`huashu-kinetic-type`、`huashu-kurzgesagt`、`huashu-math-3b1b`、`huashu-object-3d`、`huashu-storytime`、`huashu-talking-head`、`huashu-ui-space`、`huashu-vox-collage`、`huashu-whiteboard`、`huashu-finance-chart`，以及 `huashu-art-showreel`），并在 `references/` 下整合了运动语言库、导演节奏配色与口播包装方法。本 skill 不引入其 `om` CLI、Studio 或渲染管线，仅保留轻量检索索引、原版模板说明与去重后的关键实现代码（`visual-cases/shared/`），并按 OpenFilm 原生规范使用。

huashu-motion 采用 **MIT License**，版权与许可声明原文保留如下：

```
MIT License

Copyright (c) 2026 Huashu

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

随案例附带的第三方组件另有许可：GSAP 3.14.2 为 GSAP Standard "no charge" License（见 `visual-cases/shared/GSAP-LICENSE.html` 与 `GSAP-LICENSE.txt`）；three.js r186 为 MIT（见 `visual-cases/shared/THREE-LICENSE.txt`）；`runtime/clip` 与 `art-motion` 引擎源自 huashu-art-motion（MIT，见 `visual-cases/shared/clip/LICENSE`、`visual-cases/shared/clip/NOTICE.md` 与 `visual-cases/shared/art-motion/LICENSE`、`NOTICE.md`）；字体为 SIL OFL 1.1，随对应原生模板按需提供，且随字体附带 `OFL.txt` 与逐字体版权清单 `LICENSES.md`（亦见 `visual-cases/shared/OFL.txt` 与 `LICENSES.md`）。原项目中非 MIT 授权的「豆子花叔」卡通形象未纳入本 skill：`storytime` grammar 中对应绘制已替换为不含特定人物识别特征的中性几何讲述者。

## 引用了 lemo-opuscar（风格设计语法扩展库）

后端按案例提供 LemoLab/lemo-opuscar 0.1.0 的 MIT 创作说明、STYLE.md、核心绘图辅助代码和只读 demo 技术源码。保留原始 LICENSE 和 CREDITS。未引入样片视频、静帧、第三方素材包及配乐、配音。

lemo-opuscar 采用 **MIT License**，版权与许可声明原文保留在后端示例库 `style-grammars/LICENSE-lemo-opuscar.txt`：

```
MIT License

Copyright (c) 2026 LemoLab

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## 引用了 mg-styles-15（风格提示词与代码原例）

后端按风格提供 **Vincentwei1021/mg-styles-15** 的 15 份原版风格提示词与评审标准，并只精选 2 个零外部重资产依赖的 demo 源码（`mg-01-flat-vector`、`mg-20-pixel`），另附上游创作指南与署名文件。未引入样片视频、乐器采样、字体文件、照片/纸张纹理与 Blender 工程。

mg-styles-15 采用 **MIT License**，版权与许可声明原文保留在后端示例库 `mg-styles/LICENSE-mg-styles-15.txt` 与 `native/mg-styles-15/common/LICENSE`：

```
MIT License

Copyright (c) 2026 Vincentwei1021

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## 案例预览

本 Skill 不分发案例截图参考与本地浏览页。早期版本的代表图来自 doorlessai/explainer-video 4.0.0 的 docs/cards 及对应 demo 的本地离线采样，原作者 Crazy Mei，MIT 授权见后端示例库 `visual-cases/LICENSE-explainer-video.txt`；现已全部下线，仅保留轻量检索索引、原版风格说明与关键实现代码。已标记第三方素材的案例只保留出处和说明。

原生创作包另附各来源 LICENSE。Huashu 按模板复制所需 OFL 字体，保留后端示例库 shared 目录中的 `OFL.txt` 与 `LICENSES.md`。授权边界见原生创作包自带的 `THIRD_PARTY.md`。
