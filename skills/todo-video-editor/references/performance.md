# 本地规范与运行时下载性能

## 本地官方规范（正常创作不联网读取）

在当前 Skill 目录运行：

```bash
python scripts/service.py skill film
python scripts/service.py skill media
python scripts/service.py skill cut
```

脚本定位当前 OpenFilm launcher 指向的本机 npm 包，优先读取该版本自带的官方 SKILL.md 文件；若目录布局不同，直接调用同一个本地包中的 `openfilm.mjs skill openfilm/<名称>`。不会调用 npx、查询 npm registry 或抓取 GitHub 上的规范。输出版本和文件来源（stderr），正文在 stdout；请完整读取，必要时按官方文档引用读取其对应本地文件。

- 同一会话同一版本且规范内容仍在上下文中，按需读一次。上下文丢失或版本变更时重新读。
- 旧版 npx shim 只在唯一可辨认的本地 OpenFilm 缓存存在时复用。如果缓存有多个版本，不猜测版本；管理员可设置 `OPENFILM_PACKAGE_DIR` 指向实际安装包根目录（其中应有 `package.json` 和 `bin/openfilm.mjs`）。
- 缺失本地 OpenFilm 才执行 `doctor --fix --no-login` 安装运行时；如果安装后仍不可读，输出错误并停止依赖该规范的工作。不要默认用网络上的最新版规范代替实际安装版本。
- 如果管理员主动升级 OpenFilm，此后重新读取其本地规范。

## 国内镜像、回退与缓存（主要针对 Windows）

脚本优先复用已安装工具；只有缺失运行时才下载。安装包下载保存到 `~/.todo-video-editor/runtime/cache`（可用 `TODO_VIDEO_EDITOR_RUNTIME` 覆盖），验证 SHA256 后再安装。

| 运行时 | 默认策略 | 可选环境变量 |
| --- | --- | --- |
| Node.js | npmmirror Node 镜像 → nodejs.org 官方 dist；按版本校验 ZIP | `TODO_VIDEO_EDITOR_NODE_MIRROR` |
| OpenFilm npm | registry.npmmirror.com → registry.npmjs.org；仅单次 npm 安装参数，不修改系统 npm 配置 | `TODO_VIDEO_EDITOR_NPM_REGISTRY` |
| FFmpeg + ffprobe | 自定义国内 HTTPS CDN/本地 ZIP（如配置且哈希正确）→ 已验证的缓存 → Gyan.dev 原始完整 essentials ZIP | `TODO_VIDEO_EDITOR_FFMPEG_URL`、`TODO_VIDEO_EDITOR_FFMPEG_SHA256` |
| 绘图 Chromium | 保留 OpenFilm 自己的原生下载与复用机制 | 不注入未经确认支持的浏览器镜像参数 |

Node 镜像路径参考 https://docs.nvm-windows.com/features/mirrors/ ；FFmpeg 原始 Windows 构建及 SHA256 见 https://www.gyan.dev/ffmpeg/builds/ 。

没有确认与当前 Gyan essentials 最新 ZIP 完全等价且长期可用的公共国内加速地址，因此不默认写入第三方代理或降级到旧版 FFmpeg。已有可配置的同包国内镜像能力；建议维护者将验证过的 Gyan essentials ZIP 放在自己的国内对象存储/CDN，配置下载地址和原始 SHA256。没有配置时继续原下载源。镜像不可达或哈希不匹配会回退，不安装不完整的文件。

PowerShell 示例（替换示例 URL 和 SHA256 为实际发布的值；普通用户不需要手工执行）：

```powershell
$env:TODO_VIDEO_EDITOR_FFMPEG_URL = "https://your-cdn.example/runtime/ffmpeg-release-essentials.zip"
$env:TODO_VIDEO_EDITOR_FFMPEG_SHA256 = "<实际64位SHA256>"
python scripts/service.py doctor --fix --no-login
```

也可以让 URL 变量直接指向已下载的本地 ZIP，SHA256 使用可信发布源提供的值。只读取 ZIP，不重新下载。下载采用 HTTPS、有限超时、进度输出、临时文件与 SHA256 校验；失败后回退一次，不无限尝试。macOS/Linux 的 Node/FFmpeg 自动安装范围与原版本一致，使用系统包管理器安装缺失工具。

注意：npm 命令本身仍需 Node；首次 `npx` 获取 Todo npm 包之前可指定 `--registry=https://registry.npmmirror.com`。镜像实际速度取决于用户网络；缓存命中才保证不重新下载。
