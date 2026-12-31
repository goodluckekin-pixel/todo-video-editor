# OpenFilm 本地预览与导出

## 本地 film 命令

```bash
python scripts/preview.py studio <项目目录>                 # 默认交付：原生 Studio 页，前台常驻（后台任务启动）
python scripts/preview.py projects --all --json             # 列出全部项目（只读）
python scripts/preview.py projects [limit]                  # 最近项目（默认20，兼容旧调用）
python scripts/preview.py look <项目目录>                 # 默认分级验收：整片概览 + 每个可见片段的全尺寸检查帧
python scripts/preview.py look <项目目录> [时间点]         # 只画指定时间点（单帧/多点一张接触图）
python scripts/preview.py look <项目目录> --fast           # 仅整片概览接触图，不出全尺寸帧
python scripts/preview.py look <项目目录> --strict         # 全量复核：检查点 + 开始、中段、结束前
python scripts/preview.py open <项目目录或名称>             # 启动/复用 Studio 后立刻返回（一次性查看；serve 是同义别名）
python scripts/preview.py render <项目目录> --confirmed [参数] # 仅在用户明确要导出时使用
```

### 看画面（最常用）

```bash
python scripts/preview.py look "C:/.../项目" "8 30 60"
```

时间参数沿用 `openfilm film look`：

- 单个时间 `8` —— 一帧
- 多个时间 `8 30 60` —— 一张接触图
- 区间 `3-6` —— 该区间 12 帧
- 留空 —— 全片 12 帧接触图

脚本会打印画面信息、双绘一致性结果，并在 `IMAGES:` 后列出图片绝对路径。用看图工具打开这些路径，不要只凭文字描述判断画面。

> 双绘检查是确定性验证：同一时间点画两次必须一致。出现 `✗ different pictures` 说明画面里有非时间因素，要先修再渲染。**双绘通过不代表布局通过，不能替代画面检查。**

### 验收抽帧规则（强制）

**联系表只用于快速概览，不能作为验收依据。** 缩略图会压缩文字并掩盖元素重叠；验收必须逐张打开全尺寸单帧。

**默认用分级验收**（不带参数直接跑）：

```bash
python scripts/preview.py look "C:/.../项目"
```

1. **整片概览**。看 `OVERVIEW:` 的合成接触图，初查构图变化、黑帧和明显错位。`--fast` 仅做概览，跳过自动解析和逐帧验收。
2. **全尺寸复核**。按 `FRAMES:` 的片段、阶段和时间，逐张打开 `IMAGES:` 列出的图。默认输出到 `look-graded/`。每次查看的是该时刻所有轨道的合成画面。若覆盖层遮住主体，补查可见时段。重叠轨道可在同一时刻出现。

### 选择检查点

可在 `film.html` 同目录按需写入 `review-times.json`。这是验收脚本的可选参数文件，不改变 OpenFilm 时间轴。键用片段显式且唯一的 id，值为相对该片段在时间轴起点的秒数，按变速后的播放时间计算，包含 0、不含终点。裁剪、变速或改 id 后复核配置。

```json
{"title":[1.2,2.8],"product":[0.5]}
```

例如 title 在第 4 秒开始，以上设置会看全片第 5.2 和 6.8 秒。选取文字全部出现、动作接触、最密布局或转场两侧等实际关键状态。未指定的片段默认取可见时长的 65%，仅为估算。检查点落在退场或遮挡阶段时，必须补抽真正的关键状态。

`--strict` 将开始后、中段、结束前与上述检查点合并去重，保存到 `look-strict/`。不与 `--fast` 或手动时间混用。手动补抽全尺寸帧每次只传单个时间；多个时间或区间输出联系表。修复后重新检查受影响的全部关键帧及相邻切点。

自动模式解析可见 section 中的 iframe、img、video，处理 at、#t、speed 和多轨合成，忽略隐藏轨及音频。新写的图片与代码片段明确给出 `#t=0,长度`。本地视频未给出终点时调用 ffprobe。依赖动态页面自身时长等无法静态解析的情况会报错。可用 `--fast` 看概览，再依据已核实的真实时间逐个手动抽帧，确保覆盖所有可见片段，不猜测时长。

按镜头实际内容检查布局与安全区：

- 竖屏 1080×1920：字幕区约 `y=1530–1690`，镜头内容控制在 `y<1500`；其他画布按比例换算。
- 有标题、标签、分栏或说明时，检查各自的阅读空间，无需给每个镜头套用固定分区。
- 检查意外重叠、贴边裁切和压字幕。有意的遮挡、出画或满幅背景应保留关键信息的可读性与字幕安全区。

### 预览交付（默认）/ 渲染

做完视频后的默认交付是 **OpenFilm 原生 Studio 预览页**：和桌面端是同一个页面，可以在网页里继续编辑、播放、导出。不是另造的播放器，也不是 MP4。

**预览地址就是 `PREVIEW_URL`，形如 `http://127.0.0.1:4747/open?key=...&to=/projects/<id>`**（Studio 自己的 `/open` 路由）。它不是 `film.html` 文件路径，也不是 `assets/` 里的媒体——把 `film.html` 交给用户打开是错的，那里无法播放/编辑/导出。脚本通过 Studio 的 `/api/open` 直接取这个标准地址，不再从命令文本里猜。

**打开预览前先看服务是否已启动，已启动就直接拿地址、不要重复起常驻任务**：

- 已经有一个 `preview.py studio` 后台任务在跑（服务常驻）→ 不要再起一个 `studio`；直接用一次性命令 `python scripts/preview.py open "C:/.../项目"` 让 Studio 切到该项目并打印 `PREVIEW_URL`，拿完就返回。
- 没有任何 Studio 在跑 → 用长期后台任务启动常驻命令（不要等它返回）：

```bash
python scripts/preview.py studio "C:/.../项目"
```

`studio` 命令会：

- 先检测已运行的 Studio：若已在跑就复用（打印 `reusing the already-running Studio`），不会启动第二个监督进程；
- 没有才以前台方式运行 Studio 监督进程，等 `/api/health` 通过后打开指定项目；
- 打印 `PREVIEW_URL` / `PREVIEW_TYPE` / `PREVIEW_STUDIO`；
- 之后一直保持 attach，不自行退出。

Studio 进程属于后台任务而不是一次性命令的子进程，工具运行时就不会在命令返回时把它清理掉，页面可以反复打开。脚本固定设置 `OPENFILM_NO_BROWSER=1`，不让 CLI 弹外部浏览器。若 Studio 意外退出，重跑 `studio` 会重新启动。

只有用户明确说“导出 / 渲染 / 要 MP4”时，才运行：

```bash
python scripts/preview.py render "C:/.../项目" --confirmed --fps 30 --loudness -14
```

`render` 没有 `--confirmed` 会直接拒绝执行，防止做完视频后误导出 MP4。

