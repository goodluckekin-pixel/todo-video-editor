---
name: todo-video-editor
description: "按 OpenFilm 原生规范创作视频（frame(t) + 一镜一页，画面风格由需求决定），用预设的图度线上服务生成配音、音乐、音效、图片、视频等素材，并预览、渲染 OpenFilm 项目。创作必须依照 OpenFilm：做/改画面前先读 npx -y openfilm@latest skill openfilm/film 全文，画面用 frame(t) 代码绘制；gateway API 只作素材来源，生图/生视频不是画面生成方式。素材生成直连 api.chutuhao.com 的 Studio Gateway，不经过插件宿主。做完视频默认交付常驻的 OpenFilm 原生 Studio 预览页，不主动导出 MP4。登录直连 api.chutuhao.com 设备授权，服务地址已预设。"
version: "0.3.13"
---

# Todo Video Editor

这个 skill 管三件事，边界必须分清：

1. **画面创作：依照 OpenFilm 原生规范**。`frame(t)` 纯函数、一镜一页。做或改画面前，先加载官方 film skill（见下），画面风格由需求决定。
2. **素材生成：走预设的图度线上服务**。`service.py get tts/music/sfx/image/video` 直连 Studio Gateway，产物下载到 `assets/` 当素材。
3. **预览与渲染：用本机 openfilm CLI**。打开原生 Studio 预览页、抽帧检查、导出 MP4。

**最重要的一条：gateway API 只是素材供应商，不是画面生成器。** 生图（`get image`）/ 生视频（`get video`）产出的是往工程里用的素材，不能用它代替画面创作。视频的画面必须按 OpenFilm 的方式用代码画出来。桌面端只是 Studio（本地 web 服务）+ 一个 Electron 壳；壳可以不要，但创作规范不能丢。

## 先读官方约定（做/改画面前必做）

在新建或修改任何画面（`film.html`、`*.html` 页面、`frame(t)`）之前，先读 OpenFilm 原生的 film skill 全文：

```bash
npx -y openfilm@latest skill openfilm/film
```

它约定了画面的根本规则，这里摘录最关键的几条：

- **画面只依赖 t**：`window.film.frame(t)` 在任意时刻画出完整画面；同一个 t 必须画出同一张图（双绘检查就是验证这个）。不要动画循环、不要 autoplay，由宿主调用 `frame(t)`。
- **一镜一页**：一个镜头一个 `*.html` 页面，`film.html` 用 `<section>` 轨道把它们和素材剪接起来；公用的字体/颜色/logo 放共享文件。
- **页面无声音**：所有声音都是 `film.html` 里的 `<audio>` clip；字幕是同名 `.vtt`，一句一 cue、句内逐词时间戳，不要在页面里画字幕。
- **素材是 clip**：生图/生视频/配音下载到 `assets/` 后，作为 `<img>` / `<video>` / `<audio>` clip 接入时间线，它们是画面的组成材料，不是画面本身。

做媒体素材时再读 `npx -y openfilm@latest skill openfilm/media`；要往时间轴放文件时读 `openfilm/cut`。官方约定是源头，本节只是提醒，冲突时以官方 skill 为准。

## 前提与固定配置

本机需要 `openfilm` CLI（Node 22.18+ 和 ffmpeg）。脚本默认调用用户目录下的 `bin/openfilm.cmd`（Windows）或 `bin/openfilm`（macOS/Linux）；换机器时先运行 `python scripts/service.py doctor --fix`，它会自动下载缺失的 Node、openfilm CLI、ffmpeg/ffprobe 和绘图浏览器，并写入本机启动脚本。也可用环境变量 `OPENFILM_BIN` 手动指向 openfilm 启动脚本。项目库目录默认 `~/Videos/OpenFilm/Projects`，可用 `OPENFILM_PROJECTS` 覆盖。

本 skill 固定使用：

```text
TODO_PRODUCT_STUDIO_API_URL = https://api.chutuhao.com/api/v1
provider                    = platform
```

**不要让用户输入 API 地址、key 或选服务商。** 如果账号没登录，只做一次登录：

```bash
python scripts/service.py login
```

登录直连 `https://api.chutuhao.com/api/v1` 的设备授权接口（`auth/todo/device` → `auth/todo/device/token` → `todo/studio-key`），把拿到的长期 key 写入 `~/.openfilm/providers.json` 的 `keys.platform`。不修改 OpenFilm 源码，也不需要本地 Studio 参与登录。

工具脚本均为 Python 标准库，零第三方依赖：

- `scripts/preview.py`：项目 / 抽帧 / 原生 Studio 常驻预览 / 显式确认后的渲染
- `scripts/service.py`：环境体检与自动修复 / 登录状态 / 能力列表 / **gateway 直连媒体生成**

## 本地 film 命令

```bash
python scripts/preview.py studio <项目目录>                 # 默认交付：原生 Studio 页，前台常驻（后台任务启动）
python scripts/preview.py projects [limit]                  # 列出有 film.html 的项目
python scripts/preview.py look <项目目录> [时间点]           # 抽帧/接触图 + 双绘检查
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

> 双绘检查是确定性验证：同一时间点画两次必须一致。出现 `✗ different pictures` 说明画面里有非时间因素，要先修再渲染。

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

## 线上服务命令

```bash
python scripts/service.py doctor [--project <目录>]
python scripts/service.py doctor --fix [--project <目录>] [--no-login]
python scripts/service.py update --check
python scripts/service.py update
python scripts/service.py status
python scripts/service.py login [--no-browser]
python scripts/service.py models
python scripts/service.py get <verb> [参数]        # 直连 gateway 生成
```

### 环境体检（开始前先跑这个）

```bash
python scripts/service.py doctor
python scripts/service.py doctor --project "C:/.../项目"
```

`doctor` 不登录、不下载、不生成媒体、不扣额度，会检查：

- Python 版本
- openfilm CLI 路径
- openfilm runtime：Node、ffmpeg、ffprobe、浏览器、数据目录等
- 固定服务地址 `/studio/capabilities`
- Studio 是否运行
- 登录态 / platform key 是否可供 skill 使用
- 项目目录是否有 `film.html`
- WorkBuddy / OpenFilm installed 技能位置

输出 `doctor: OK` 才能认为环境完整。输出 `doctor: NEEDS ACTION` 时运行：

```bash
python scripts/service.py doctor --fix [--project <目录>]
```

`doctor --fix` 会自动做这些事：

- 缺 Node：下载 Node LTS 到 `~/.todo-video-editor/runtime/node`
- 缺 openfilm CLI：`npm install -g openfilm@latest`，必要时写入 `~/bin/openfilm.cmd` 启动脚本
- 缺 ffmpeg / ffprobe：下载 FFmpeg 到 `~/.todo-video-editor/runtime`
- 缺绘图浏览器：调用 `openfilm open` 触发首次下载（约 100 MB）
- 技能安装位置缺失：同步到 WorkBuddy 与 OpenFilm installed
- platform key 缺失、过期或被桌面端封存：自动拉起直连 api.chutuhao.com 的设备登录，等待用户在浏览器授权

不能自动修复的项目会保留在最终 doctor 报告里：服务不可达、项目没有 `film.html`、数据目录不可写、登录超时等。加 `--no-login` 可以只修运行时、不拉起登录。

### 更新 skill 本体

更新和安装运行时是两件事：

```bash
python scripts/service.py update --check   # 只检查远端有没有新版本
python scripts/service.py update           # 明确更新 skill 本体
```

`update --check` 读取更新 manifest，对比本地 `SKILL_VERSION` 和远端 `version`，不会改文件。

`update` 在发现新版本时会：

- 下载 manifest 指向的 zip / tar.gz / 本地目录包
- 找到包里的 `SKILL.md` 根目录
- 先备份当前四处副本到 `~/.todo-video-editor/backups/`
- 覆盖工作源、WorkBuddy、OpenFilm installed、library 四处
- 最后自动跑 `doctor --fix --no-login`

更新源用以下任一方式配置，优先级从高到低：

1. 命令行：`--manifest <URL或路径>`
2. 环境变量：`TODO_VIDEO_EDITOR_UPDATE_MANIFEST`
3. `.source.json` 的 `update.manifest`

manifest 格式：

```json
{
  "name": "todo-video-editor",
  "version": "<新版本号>",
  "package": "https://example.com/todo-video-editor-vX.Y.Z.zip"
}
```

`package` 也可以写相对路径、`file://` 目录、tar.gz 或 zip。发布时把 `.source.json` 的 `update.manifest` 填成真实地址即可；未配置时 `update --check` 会明确失败，不会假装成功。

### 检查状态

```bash
python scripts/service.py status
```

输出：

- 固定服务地址
- openfilm CLI 是否可用
- Studio 是否运行
- 账号登录状态 / platform key 是否已连接（不打印 key）
- `/studio/capabilities` 是否可达、服务端开放了哪些 verbs

如果状态显示 `sealed (desktop app only)`，说明凭据是桌面端封存的；由 skill 自己启动的 CLI Studio 读不到它，需要运行一次 `service.py login`，让 skill 拿到可用的本地登录态。若显示 `expired (run login again)`，说明 key 已过期，需要重新授权。

### 登录

```bash
python scripts/service.py login
# 不方便自动打开浏览器时：
python scripts/service.py login --no-browser
```

登录完全由 skill 自己完成，不启动本地 Studio，也不改 OpenFilm 代码：

1. `POST https://api.chutuhao.com/api/v1/auth/todo/device` 申请设备码
2. 打印并尝试打开 `verification_url`，用户在浏览器完成授权
3. 按返回的 `interval` 轮询 `POST .../auth/todo/device/token`，`428` 表示继续等待
4. 拿到 `refresh_token` / `access_token` 后，`POST .../todo/studio-key` 换取长期 key
5. 写入 `~/.openfilm/providers.json`：`keys.openfilm`、`keys.platform`、`accounts`、`platformKeyAccount`，并清理 `expiredPlatformAccount` / `off`

之后不再需要配置 key。`doctor --fix` 在检测到 key 缺失、过期或被封存时会自动调用这个流程；登录页仍需用户在浏览器完成授权，skill 会自动等待结果（最长 5 分钟）。

### 看服务端开放了哪些媒体能力

```bash
python scripts/service.py models
```

直接读取 `https://api.chutuhao.com/api/v1/studio/capabilities`，列出服务端当前下发的 verbs 与 models。不启动 Studio，不依赖插件，也不写死模型列表——服务端下发什么就显示什么。每个 verb 的调用参数见下方速查表。

### 生成素材（不是画面）

**这里产出的都是素材，下载到 `assets/`，最后由你在 `film.html` 里用 clip 接入画面。** 不要用生图/生视频代替 `frame(t)` 画面创作——画面必须按上一节的 OpenFilm 规范用代码画。

两个参数概念不要混：
- `--model` 是生成引擎，如 `seed-tts-2.0`、`seed-icl-2.0`；可省略，省略时由服务端选默认。
- 其他 `--xxx` 都是该 verb 的业务参数，直接转发给服务端。**必填参数必须给**，否则服务端返回 `HTTP 400: xxx 必填`。

当前可用 verb 及各自必填参数（`models` 为准，此处是速查）：

| verb | 必填参数 | 说明 |
| --- | --- | --- |
| `voice` | 无 | **查音色**：`get voice` 列出当前可用的全部 TTS 音色（`voiceId` / 名称 / 语言 / 性别），是 `--voice` 的权威来源 |
| `tts` | `--text`、`--voice <音色ID>` | 配音；音色 ID 用 `get voice` 查，见下方说明 |
| `music` | `--prompt` | 背景音乐 |
| `sfx` | `--prompt` | 音效 |
| `image` | `--prompt` | 素材图 |
| `video` | `--prompt` | 素材视频 |
| `asr` | `--src '{"ref_id":"u_..."}'` | 转写，源是服务端文件引用 |
| `cutout` | `--src '{"ref_id":"u_..."}'` | 抠图，源是服务端文件引用 |
| `image-search` | `--prompt` | 搜图 |
| `video-search` | `--prompt` | 搜视频 |
| `web-search` | `--query "关键词"` | 联网搜索，1~3 条 |

其他常用可选参数：`--sec`（时长）、`--ratio`（比例）、`--out`（输出路径），按 verb 支持情况传。

**音色 ID 从哪来**：先跑 `get voice`，它会列出服务端当前全部可用音色及其 `voiceId`；把其中的 `voiceId` 传给 `tts` 的 `--voice`。音色 ID **不在 capabilities 里**（capabilities 只给模型），只能从 `get voice` 查。例如：

```bash
python scripts/service.py get voice    # 列出全部音色，取 voiceId
python scripts/service.py get tts --text "你好" --voice "zh_female_tuanzi_uranus_bigtts"
```

**关于 `voice` verb**：`voice` 是**查询接口**，走网关的 `/studio/voices`，不是生成作业——所以 `get voice` 不需要 `--model`、不提交 `/studio/jobs`。早期把它当作业提交会报 `HTTP 400: 平台还不支持 verb="voice"`，那是调用方式错了，现已修正为直接查询音色列表。

在项目目录内运行：

```bash
python scripts/service.py get tts --text "你好" --voice "zh_female_tuanzi_uranus_bigtts" --out assets/audio/vo/test.mp3
python scripts/service.py get music --prompt "科技感背景音乐" --sec 15 --out assets/audio/music/bgm.mp3
python scripts/service.py get sfx --prompt "清脆提示音" --sec 2 --out assets/audio/sfx/tip.mp3
python scripts/service.py get image --prompt "产品海报" --ratio 16:9 --out assets/image/poster.png
```

如果不在项目目录：

```bash
python scripts/service.py get --project "C:/.../项目" tts --text "你好" --voice "zh_female_tuanzi_uranus_bigtts"
```

脚本直连固定服务的 Studio Gateway：POST `/studio/jobs` 提交作业（用 `client_request_id` 保证幂等），GET `/jobs/{id}?wait=1` 轮询，下载结果到项目的 `assets/`。TTS 还会把逐词结果整理成 OpenFilm 期望的 VTT（一句一个 cue、句内时间戳标记）。

不经过 OpenFilm 插件宿主，所以没有音色路由误判、静态 models 缺失或插件宿主被清理的问题。OpenFilm 仍负责把 `assets/` 里的素材接入工程、预览与渲染。

## 硬规则

- **画面创作依照 OpenFilm，gateway 只作素材供应商**：做或改画面前先跑 `npx -y openfilm@latest skill openfilm/film` 读全文，用 `frame(t)` 纯函数 + 一镜一页创作画面（风格由需求决定）。绝不把 `get image` / `get video` 当作画面生成方式；它们只是往 `assets/` 补素材，要用 clip 接入工程。
- 预览时不要让 CLI 打开外部浏览器：两个脚本都固定 `OPENFILM_NO_BROWSER=1`。
- 做完视频**默认交付原生 Studio 预览页的 `PREVIEW_URL`**（形如 `http://127.0.0.1:4747/open?key=...&to=/projects/<id>`），绝不是 `film.html` 文件路径。若已有 Studio 在服务，用一次性 `preview.py open <项目>` 直接拿地址、不要重复起常驻 `studio` 任务；没有服务才用长期后台任务启动 `preview.py studio <项目>`。不要主动 `render` 或导出 MP4，只有明确要求导出时才 `preview.py render --confirmed`。
- 不要用一次性 `openfilm open` / `preview.py open` 当常驻方案：它启动后立刻退出，子进程会被运行时清理，表现为页面“看一遍就打不开”。
- 媒体生成直连 gateway，不进入 OpenFilm 插件宿主，也不注册任何 provider；skill 不携带插件文件。
- 用 `service.py models` 查看服务端下发的全部 verb 和参数速查表；缺必填参数会被服务端 400 拒绝。`tts` 的音色 ID 用 `service.py get voice` 查 `/studio/voices`，不要硬猜音色，也不要把 `voice` 当生成作业提交。
- `look` 返回绝对路径，直接用看图工具打开；不要凭文字描述画面。
- 任何生成媒体或排查环境前，先运行 `service.py doctor`；`doctor: NEEDS ACTION` 时运行 `doctor --fix`，复检通过前不要继续生成媒体。
- 更新 skill 本体只用 `service.py update`；不要用 `doctor --fix` 假装更新，它只同步本机已有副本，不拉取远端新版。
- 生成媒体必须先确认服务状态；`doctor --fix` 会自动拉起登录，登录未完成就停止，不要假装成功。
- 登录态必须来自 `api.chutuhao.com` 的设备授权流程；不要让用户手动填 key，也不要再改 OpenFilm 源码来接入登录。
- 不要让用户配置 API 地址、key、provider 或模型列表；地址和 provider 已固定，模型由服务端 capabilities 下发。
- 媒体生成可能消耗平台额度；作业用 `client_request_id` 幂等，重复执行同一请求不会重复扣费。生成前确认用户意图。
- 没装 openfilm 时先运行 `doctor --fix`；自动修复仍失败时脚本返回明确错误和 127，不要伪造预览或生成成功。
- 生成素材后，按 `openfilm/film` 的规范用 clip 把 `assets/` 里的文件接入 `film.html`；字幕用同名 `.vtt`，不要在页面里画字幕。

## 覆盖场景

- 用户说“做个视频 / 做动画 / 改画面” → **先读 `npx -y openfilm@latest skill openfilm/film`**，按 `frame(t)` + 一镜一页创作画面；需要配音/配乐/贴图时用 `service.py get` 补素材。
- 用户说“看看项目效果” → `preview.py look`。
- 用户说“做完了 / 给我预览” → 服务未启动则后台任务启动 `preview.py studio <项目>`、已启动则用 `preview.py open <项目>` 复用；交付原生预览 `PREVIEW_URL`（`/open?...` 地址，不是 film.html），不导出 MP4。
- 用户说“我要在时间轴上调 / 在网页里改” → 同一个 `PREVIEW_URL` 就是原生编辑页，无需换方案。
- 用户说“导出 / 渲染视频 / 我要 MP4” → 先确认这是明确导出意图，再 `preview.py render --confirmed`。
- 用户不知道项目在哪 → `preview.py projects`。
- 用户说“有哪些音色 / 换音色 / 查声音” → `service.py get voice` 列出真实音色，再按 `voiceId` 配音。
- 用户说“配音 / 生成音乐 / 音效 / 生图 / 抠图 / 转写 / 翻译 / 搜素材” → `service.py get ...`。
- 用户说“为什么没连上 / 要配置什么” → `service.py status`；缺失时 `service.py login`，不要让用户填服务商配置。

## 授权与引用

本 skill 遵循 OpenFilm 的原生创作规范并调用本机 `openfilm` CLI，引用了 OpenFilm 项目（MIT License）。完整的授权声明、OpenFilm 版权与许可原文、商标说明见同目录的 `NOTICE.md`；本 skill 自身授权见发布包根目录的 `LICENSE`。本 skill 不是 OpenFilm 官方产品，也不修改其源码。
