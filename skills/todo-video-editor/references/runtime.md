# 环境、登录、更新

## 本机 Python 与安装路径

示例用 Python 3.10+。找不到 python 命令时运行 `node scripts/python.mjs service doctor` 或 `node scripts/python.mjs preview projects --json`。入口尝试系统 Python、Windows py 启动器和 uv 已安装的解释器，不下载 Python。也可用 `TODO_VIDEO_EDITOR_PYTHON` 指向解释器绝对路径。

在源码根目录用 `node bin/cli.mjs check --target all` 核对安装位置与版本。npm CLI 的 install、update、check 可指定 `--target agents` 单独操作用户目录下的 .agents/skills。省略该参数沿用原默认目标。此选项不改变 service.py 自更新机制。

## 前提与固定配置

本机需要 `openfilm` CLI（Node 22.18+ 和 ffmpeg）。脚本默认调用用户目录下的 `bin/openfilm.cmd`（Windows）或 `bin/openfilm`（macOS/Linux）；换机器时先运行 `python scripts/service.py doctor --fix`，它会自动下载缺失的 Node、openfilm CLI、ffmpeg/ffprobe 和绘图浏览器，并写入本机启动脚本。也可用环境变量 `OPENFILM_BIN` 手动指向 openfilm 启动脚本。运行时镜像与本地规范读取见 [performance.md](performance.md)。项目库目录默认 `~/Videos/OpenFilm/Projects`，可用 `OPENFILM_PROJECTS` 覆盖。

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

## 线上服务命令

```bash
python scripts/service.py skill film|media|cut
python scripts/service.py doctor [--project <目录>]
python scripts/service.py doctor --fix [--project <目录>] [--no-login]
python scripts/service.py update --auto
python scripts/service.py update --check
python scripts/service.py update
python scripts/service.py status
python scripts/service.py login [--no-browser]
python scripts/service.py models
python scripts/service.py get <verb> [参数]        # 直连 gateway 生成
```

### 环境体检（需要生成媒体或排查环境时运行）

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

- 缺 Node：下载 Node LTS（国内镜像优先）到 `~/.todo-video-editor/runtime/node`
- 缺 openfilm CLI：`npm install -g openfilm@latest`，必要时写入 `~/bin/openfilm.cmd` 启动脚本
- 缺 ffmpeg / ffprobe：下载 FFmpeg（自定义 CDN/本地 ZIP 或原源、验证缓存优先）到 `~/.todo-video-editor/runtime`
- 缺绘图浏览器：调用 `openfilm open` 触发首次下载（约 100 MB）
- 技能安装位置缺失：同步到 WorkBuddy 与 OpenFilm installed
- platform key 缺失、过期或被桌面端封存：自动拉起直连 api.chutuhao.com 的设备登录，等待用户在浏览器授权

不能自动修复的项目会保留在最终 doctor 报告里：服务不可达、项目没有 `film.html`、数据目录不可写、登录超时等。加 `--no-login` 可以只修运行时、不拉起登录。

### 更新 skill 本体

更新和安装运行时是两件事。

#### 24 小时自动检查（默认启用）

- 每个新会话首次使用 Skill 时执行 `python scripts/service.py update --auto`；普通服务/项目入口也自动兜底。首次检查或距上次尝试达到 24 小时才请求版本清单；24 小时内复用本地状态，不访问更新网络。
- 检查记录保存于 `~/.todo-video-editor/runtime/update-check.json`（随 `TODO_VIDEO_EDITOR_RUNTIME` 变化），多份 Skill 共用同一运行时缓存，并使用非阻塞文件锁防止重复并发请求。切换更新清单来源时重新检查。
- 检查只读取版本清单，最长等待约 4 秒；失败也记录尝试时间，24 小时内不自动重试。无后台任务、无静默安装。用户不使用 Skill 时不检查。
- 发现新版本时仅提示一次（同一版本 24 小时内不重复提示），原任务可以继续。已经开始制作时等安全结束再询问，用户明确同意才执行更新。
- 设置环境变量 `TODO_VIDEO_EDITOR_AUTO_UPDATE=0` 可关闭自动检查；手动检查与手动更新仍可正常使用。检查失败、缓存不可写、并发占用时直接跳过，不影响原功能。
- 本地官方规范 `service.py skill film/media/cut` 保持完全本地读取；项目列表 JSON 只在 stdout 输出项目，自动检查提示独立走 stderr。

#### 手动检查和安装


```bash
python scripts/service.py update --auto    # 自动检查：24小时缓存，只提醒
python scripts/service.py update --check   # 强制检查远端有没有新版本，不受缓存限制
python scripts/service.py update           # 明确更新 skill 本体
```

`update --check` 读取更新 manifest，对比本地 `SKILL_VERSION` 和远端 `version`，不会改 Skill 文件，也不受自动检查开关、周期限制。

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

如果状态显示 `sealed (desktop app only)`，说明凭据是桌面端封存的；由 skill 自己启动的 CLI Studio 读不到它，需要运行一次 `service.py login`，让 skill 拿到可用的本地登录态。若显示 `expired (run login again)`，说明 key 已过期，需要重新授权。注意本地存在 key 并不代表服务端仍接受它：状态显示有 key、但 `get voice` / `get tts` 返回 401 时，优先按下面的自动刷新流程恢复，不要直接判定需要浏览器授权。

### 登录与凭据刷新

```bash
python scripts/service.py login
# 不方便自动打开浏览器时：
python scripts/service.py login --no-browser
# 跳过本地校验，强制重新换取 key（仍先尝试 refresh token，必要时才要求浏览器授权）：
python scripts/service.py login --force
```

登录完全由 skill 自己完成，不启动本地 Studio，也不改 OpenFilm 代码：

1. 校验本地 platform key 是否仍被服务端接受（登录与 `doctor --fix` 都会校验，不再仅凭 key 存在就跳过）
2. 若 key 失效，先用已保存的 `refresh_token` 调用 `POST .../auth/todo/refresh` 换取新的 access token，再 `POST .../todo/studio-key` 换取长期 key，全过程无需浏览器
3. 只有 refresh token 也失效时，才走设备授权：`POST https://api.chutuhao.com/api/v1/auth/todo/device` 申请设备码
4. 打印并尝试打开 `verification_url`，用户在浏览器完成授权
5. 按返回的 `interval` 轮询 `POST .../auth/todo/device/token`，`428` 表示继续等待
6. 拿到 `refresh_token` / `access_token` 后，`POST .../todo/studio-key` 换取长期 key
7. 写入 `~/.openfilm/providers.json`：`keys.openfilm`、`keys.platform`、`accounts`、`platformKeyAccount`，并清理 `expiredPlatformAccount` / `off`

之后不再需要配置 key。日常查询/生成遇到 401/403 时，`studio` 会自动用已保存的 refresh token 换 key 并重试一次，刷新提示只写到 stderr。`doctor --fix` 在检测到 key 缺失、过期、被封存或被服务端拒绝时会自动走同一恢复流程；只有 refresh token 也失效才需要用户在浏览器完成授权，skill 会自动等待结果（最长 5 分钟）。

