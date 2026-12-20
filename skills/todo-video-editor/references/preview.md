# OpenFilm 本地预览与导出

## 本地 film 命令

```bash
python scripts/preview.py studio <项目目录>                 # 默认交付：原生 Studio 页，前台常驻（后台任务启动）
python scripts/preview.py projects --all --json             # 列出全部项目（只读）
python scripts/preview.py projects [limit]                  # 最近项目（默认20，兼容旧调用）
python scripts/preview.py look <项目目录>                 # 默认分级验收：整片概览 + 每镜头 1 张全尺寸稳定帧
python scripts/preview.py look <项目目录> [时间点]         # 只画指定时间点（单帧/多点一张接触图）
python scripts/preview.py look <项目目录> --fast           # 仅整片概览接触图，不出全尺寸帧
python scripts/preview.py look <项目目录> --strict         # 全量复核：每镜头 4 张全尺寸帧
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

`look` 每次调用约 13~16 秒（重启进程 + 加载整片 + 双绘验证），所以对每镜头抽多张全尺寸帧很慢。分级验收把有限的预算花在最容易出问题的地方，分两步：

1. **整片概览**：一次 `film look` 出全片接触图（含双绘一致性检查），复制到 `look-graded/overview.png`，先确认节奏、黑帧、明显错位。**概览只看趋势，不用来验收文字和重叠。**
2. **全尺寸复核**：解析 `film.html` 镜头区间，对每个镜头的**动画完全展开稳定帧**抽 1 张全尺寸单帧（这是重叠问题高发点），复制到 `look-graded/`。

输出中 `OVERVIEW:` 是概览图，`FRAMES:` 给出镜头/阶段/时间点，`IMAGES:` 后全是全尺寸图片绝对路径。必须逐张打开 `IMAGES:` 里的图看，不能只看列表文字。实测 3 镜头片子约 35 秒，比全量 strict 快 3~4 倍。

`--fast` 只做第 1 步概览（约 25 秒），用于快速扫一遍节奏，不做全尺寸验收。

`--strict` 是最终交付前的可选全量复核：每镜头生成 4 张全尺寸帧到 `look-strict/`（开始后一点 / 中段 / **完全展开稳定帧** / 结束前一点）。当分级验收发现问题、或需要逐镜头彻底排查时用。它更慢（12 帧约 2.5 分钟），但覆盖最全。

手动指定时间点时（`look <项目> "8 30 60"`）只画这些点，不走分级流程；有字幕/说明/结论文字的镜头，要覆盖文字全部出现后的时刻。修复后要重新生成并复查该镜头全部关键帧，不能只复查被改的那一帧。若镜头区间无法解析，分级/严格模式会明确报错，不猜测时间。

布局分区按固定 lane 检查，不要靠临时“上移一点”救火：

- 竖屏 1080×1920：字幕区约 `y=1530–1690`，镜头内容控制在 `y<1500`；其他画布按比例换算。
- 标题、标签、左右栏内容、说明、结论、字幕各有固定区域，互不侵入。
- 元素重叠、贴边裁切、压字幕，即使双绘通过也算自检失败。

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

