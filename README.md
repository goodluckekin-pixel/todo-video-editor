# todo-video-editor release

This directory is both:

1. the GitHub repository source for `goodluckekin-pixel/todo-video-editor`
2. the npm package source for `@chutuhao/todo-video-editor`

Current version: **0.5.3**

## What is included

```text
skills/todo-video-editor/    the agent skill
version.json                 skill self-update manifest
bin/cli.mjs                  npm installer/updater
package.json                 npm package metadata
```

## User install

For WorkBuddy and OpenFilm:

```bash
npx -y @chutuhao/todo-video-editor@latest install
```

Update:

```bash
npx -y @chutuhao/todo-video-editor@latest update
```

Skip environment repair:

```bash
npx -y @chutuhao/todo-video-editor@latest update --no-fix
```

Inspect install targets:

```bash
npx -y @chutuhao/todo-video-editor@latest check
```

## Optional installation targets

Use `node bin/cli.mjs check --target all` in the source tree to inspect paths and installed versions.
Use `node bin/cli.mjs install --target agents --no-fix` to install only to `~/.agents/skills/todo-video-editor`.
The same flag works with update. Available targets are agents, workbuddy, openfilm and all.
Omitting the flag preserves the existing WorkBuddy/OpenFilm defaults and optional library copy.
The installer looks for Python 3.10+ on PATH, via the Windows launcher or local uv.
Set `TODO_VIDEO_EDITOR_PYTHON` to an executable path to override discovery.

## Agent Skills install

After the GitHub repo is public:

```bash
npx skills add goodluckekin-pixel/todo-video-editor \
  --skill todo-video-editor \
  -g -y
```

## 使用示例 / Quick start

安装器会打印功能示例。如果通过 `npx skills add` 安装，外部安装器不会执行本 npm CLI；安装后在支持 Skill 的对话中输入“帮助”或“你能做什么”即可查看引导。

- 列出我的所有视频项目。
- 打开第 2 个项目，继续制作。
- 帮我做一个面向普通大众、9:16 竖屏的人工智能科普视频。
- 帮我剪辑已有口播视频，添加字幕和音效。
- 推荐几个合适的配音音色让我试听。
- 打开当前项目预览；将当前视频导出为 MP4。

新建视频只收集主题、比例、目标受众三项。齐全后汇总并直接创建，不增加项目摘要确认；分镜、视觉风格按流程确认，用户需要时才安排音色试听。遇到 safe-delete 不尝试绕过或反复删除，使用允许的非破坏性编辑。

项目/规范命令（在已安装的 Skill 根目录执行）：

```bash
python scripts/preview.py projects --all --json
python scripts/service.py skill film
python scripts/service.py skill media
python scripts/service.py skill cut
```

## 下载加速 / Runtime mirrors

- 本地规范优先：读取实际安装的 OpenFilm 包，同一会话按需加载，不每次调用 npx 拉取规范。
- Node.js 和 OpenFilm npm 安装默认使用 npmmirror，失败回退官方源。
- FFmpeg 支持已验证缓存、用户自有国内 CDN 或本地 ZIP（配置 URL 与 SHA256）；未配置时保留 Gyan.dev 原始构建。没有确认兼容的新版公共国内 FFmpeg ZIP，因此不默认使用未经验证的代理或旧版镜像。
- 环境变量及说明见 [performance.md](skills/todo-video-editor/references/performance.md)。

在必须从 npm 拉取 Todo 安装包时，可选：

```bash
npx -y --registry=https://registry.npmmirror.com @chutuhao/todo-video-editor@latest install
```

## Skill self-update

### 自动检查 / Automatic update check

从 v0.3.15 开始，默认在使用 Skill 时检查更新：首次使用检查，其后距离上次尝试达到 24 小时才请求版本清单。检查结果跨会话和普通命令共享；发现新版只提醒，用户同意后才执行安装。网络异常约 4 秒超时，失败后 24 小时不自动重复尝试。没有后台定时任务，不使用 Skill 时不会请求网络。

在已安装 Skill 根目录执行：

```bash
python scripts/service.py update --auto   # 24 小时缓存检查
python scripts/service.py update --check  # 手动强制检查
python scripts/service.py update         # 用户确认后安装
```

可设置 `TODO_VIDEO_EDITOR_AUTO_UPDATE=0` 关闭自动检查。缓存位置为 `~/.todo-video-editor/runtime/update-check.json`（可通过 `TODO_VIDEO_EDITOR_RUNTIME` 改变运行时目录）。

### 更新来源 / Update source

The bundled `.source.json` points to:

```text
https://raw.githubusercontent.com/goodluckekin-pixel/todo-video-editor/main/version.json
```

Users can run:

```bash
python scripts/service.py update --check
python scripts/service.py update
```

## Offline regression tests

```bash
python -m unittest discover -s tests -v
node --check bin/cli.mjs
npm pack --dry-run
```

Tests use temporary fixtures and simulated downloads only; they do not log in or call paid media services. Tests are included in source archives, not the published npm package.

## Publish GitHub

From this directory:

```bash
git init
git add .
git commit -m "release v0.3.15"
git branch -M main
git remote add origin https://github.com/goodluckekin-pixel/todo-video-editor.git
git push -u origin main
git tag v0.3.15
git push origin v0.3.15
```

If the repository already exists, use `git clone` first and copy these files into it instead of `git init`.

## Publish npm

```bash
npm login
npm publish --access public
```

`@chutuhao/todo-video-editor` is a scoped package, so `--access public` is required for the first publish.

## Release a new version

1. Bump version in:
   - `package.json`
   - `version.json`
   - `skills/todo-video-editor/SKILL.md`
   - `skills/todo-video-editor/openfilm.json`
   - `skills/todo-video-editor/scripts/service.py`
2. Change `version.json.package` to the new tag archive.
3. Update the current version above and the expected version in `tests/test_release.py`. Run the offline regression tests.
4. Commit the release before tagging it. Check `git show HEAD:version.json` and confirm that the version and archive URL match the intended tag.
5. Create the tag on that commit. Push `main` and the new tag together with `git push --atomic origin main <tag>`. Verify that the downloaded archive contains the same `version.json` and `SKILL_VERSION` as the release commit.
6. Publish npm.

Example for `v0.3.15`:

```json
{
  "name": "todo-video-editor",
  "version": "0.3.15",
  "package": "https://github.com/goodluckekin-pixel/todo-video-editor/archive/refs/tags/v0.3.15.zip"
}
```

## Notes

- **Creation follows OpenFilm.** Before making or changing a picture, read `python scripts/service.py skill film` in full from the installed skill directory and use OpenFilm native timeline clips. Custom code shots use a pure `frame(t)`, one shot per page; images and videos (including those produced by Todo Studio Gateway) may be placed directly on the timeline as complete shots. Choose code, media-only editing, or mixed media according to the request; code shots are not mandatory.
- No API keys or credentials are stored in this package.
- Sign-in goes directly to `api.chutuhao.com` via the device flow; the long-lived key is written into the user's OpenFilm `providers.json`. OpenFilm source is not modified. If the stored key is rejected (HTTP 401), the skill first restores a fresh key from the saved refresh token and retries; browser authorization is only used when that fails. `service.py login --force` explicitly skips the local check, and `login --no-browser` suppresses auto-opening the browser.
- Runtime repair is handled by `doctor --fix`.
- Default preview is the native OpenFilm Studio page (`preview.py studio`, start it as a long-running background task so Studio stays alive). Media generation calls the Todo Studio Gateway directly (`service.py get`) with no provider plugin registered in OpenFilm. MP4 rendering requires explicit `--confirmed`.
- **Attribution:** this skill follows OpenFilm's native film conventions and calls the local `openfilm` CLI. It references the OpenFilm project (MIT License). See `skills/todo-video-editor/NOTICE.md` for the full attribution, OpenFilm's copyright/license notice and trademark note; the skill itself is MIT (root `LICENSE`). This is not an official OpenFilm product and does not modify OpenFilm's source.

## Visual references and optional motion helpers

From the skill directory use `node scripts/python.mjs search_cases 跑步 --facet tech`.
The offline index also supports art, expression, exact case ids and --limit 1..5.
Run `python scripts/search_cases.py --build` after rebuilding visual-cases/INDEX.json.
Motion modules are standalone ES modules. See references/animation-library.md.
Run `node --test tests/animation.test.mjs` from the repo root.

Maintainers can regenerate preview assets with `node tools/render-previews.cjs <explainer-video-4.0.0-root> [case-id ...]`.
Use a matching full source tree with docs/cards, docs/vendor and core/runtime.
Requires playwright-core, sharp and CHROME_BIN pointing to a local Chromium executable.
No npm dependencies are added to the installed skill. With no ids the tool resumes missing previews.
Pass explicit ids to regenerate changed cases or retry failures. Check the per-case JSON
status and review frames before release. The independent pose sheet check uses
`node tools/check-gait.cjs <output.png>` with sharp.
