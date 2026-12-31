---
name: todo-video-editor
description: "使用 OpenFilm 与实例库原版技能创建、剪辑、预览和管理视频。检查环境后由用户选定实例库风格，严格按所选原版技能执行；Todo 提供环境、授权、媒体、时间轴与预览能力。"
version: "0.5.7"
---

# Todo Video Editor

只做一件事：把实例库里的原版技能原样跑到 OpenFilm 里。分镜、创作方案、镜头设计、节奏、风格与验收标准一律以所选原版技能为准；Todo 不另立创作规则、不混用其他来源、不用自己的摘要替代原版资料。

所有脚本路径相对于本 Skill 根目录；`python` 命令不可用时，把 `python scripts/service.py` / `preview.py` 换成 `node scripts/python.mjs service` / `preview`，其余参数不变。输入“帮助”或“你能做什么”时展示 [使用示例](references/onboarding.md)。

## 1. 检查环境

```bash
python scripts/service.py doctor          # 体检；NEEDS ACTION 时运行 doctor --fix
python scripts/service.py login           # 未登录时设备授权
python scripts/service.py skill film      # 完整读取本机 OpenFilm 官方规范
```

涉及媒体或时间线时再读 `skill media`、`skill cut`。首次使用执行 `update --auto` 静默检查更新，发现新版只提醒、不阻塞任务。详见 [运行环境](references/runtime.md)、[本地规范与下载加速](references/performance.md)。

## 2. 选定风格（唯一确认点）

从实例库目录检索真实候选：`node scripts/python.mjs art_direction index` → `node scripts/python.mjs search_cases` 或 `art_direction resolve`，列出来源与卡片 ID 让用户选定；用户已点名风格或卡片 ID 时直接沿用。信息不足只一次性补问主题、比例、受众，不虚构卡片 ID。授权方式与离线说明见 [美术指导服务](references/art-direction-service.md)。

## 3. 严格按所选实例库的技能执行

```bash
node scripts/python.mjs art_direction prepare <cardId> --project "<项目>" --aspect 9:16
```

完整读取返回结果中 `read`、`style`、`guide` 指向的原版 `SKILL.md` / `AGENTS.md` / `STYLE.md` / `DIRECTOR.md` 等资料，按原版流程创作与验收，原版自带的确认节点照原版执行。Todo 只补原版不具备的第三方能力：

- 素材、配音、音色、音乐、音效走 [图度 Gateway](references/media.md)，生成额度消耗需用户授权；
- 图片、视频与生成结果由 OpenFilm 原生时间轴 clip 组织；自定义代码镜头遵守 `frame(t)` 与一镜一页；
- 需要词级时间基准时使用 `scripts/voice_timing.py`，按原版要求回填。

## 4. 交付

```bash
python scripts/preview.py look "<项目>"                  # 抽帧自检
python scripts/preview.py studio "<项目>"                # 常驻 Studio 预览，交付 PREVIEW_URL
python scripts/preview.py render "<项目>" --confirmed     # 仅用户明确要求导出时
```

命令细节见 [预览与导出](references/preview.md)。默认交付预览，不自动导出 MP4。

## 底线

- 遇到 `safe-delete` 或删除保护立即停止，不绕过；用非破坏性编辑，不删除原始素材。
- 不主动打开或展示中间页面；只交付设备授权页与最终 Studio `PREVIEW_URL`。
- 不修改 OpenFilm 源码，不要求用户输入 API 地址或密钥。

## 授权与引用

详见 [NOTICE.md](NOTICE.md) 与发布包根目录 LICENSE。
