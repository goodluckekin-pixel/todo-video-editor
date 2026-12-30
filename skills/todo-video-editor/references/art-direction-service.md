# 美术指导服务（后端示例库）

## 为什么在这里

三个原版 Skill 的资料与轻量搜索索引存放在 Todo Studio 后端的 `backend/art-direction-library/`，通过 `/api/v1/art-direction/*` 提供目录与原生资料包。**更新示例库只需更新后端目录，不需要重新发布本 Skill。** 本 Skill 不打包任何案例库文件；选型前先授权拉取轻量目录 JSON 并缓存到本机，之后的目录检索只读该缓存，选定 `cardId` 后再授权获取对应原版资料包。详见 [按来源创作](visual-cases.md)。

## 使用条件与授权（首次使用前必须告知用户并征得确认）

- **服务提供方**：Todo Studio（`https://api.chutuhao.com`，提供方：土豆 / chutuhao.com），由 `todo-product-studio` 后端提供；并非 OpenFilm 官方服务。本 Skill 的在线媒体服务也由同一提供方提供。
- **用途**：仅按用户当前视频项目的选型，拉取轻量来源索引（名称、关键词、来源与原版文件位置），并读取已选来源的原版风格说明、模板、创作指南与许可。prepare --look 会在本机运行选定案例并生成参考帧。validate 会将指定镜头 HTML 发送至该服务，须在授权范围内使用。不读取无关个人文件，不截取对话内容。原版 Skill 负责创作方法与验收标准，Todo 通过本服务与图度 Gateway 提供授权、目录、配音与词级时间戳、媒体、预览和导出能力。
- **授权方式**：`/api/v1/art-direction/*` **全部需要授权**，客户端在 HTTP 请求头携带 `Authorization: Bearer <token>`。凭据优先取环境变量 `ART_DIRECTION_TOKEN`，否则读取本机 OpenFilm `~/.openfilm/providers.json` 的 `keys.platform`（由用户本人执行 `python scripts/service.py login` 后写入）。**凭据不随 Skill 包分发，也不上传**；用户可删除本机对应凭据或联系服务提供方撤销授权。首次调用目录或指导包接口前，先向用户说明提供方、用途、费用与限制并征得确认；401/403 时提示由用户本人重新登录或设置 `ART_DIRECTION_TOKEN`，不代为发起新的设备授权。
- **费用与额度**：目录、选型、指导包与校验为只读查询，不消耗媒体生成额度；地址可通过环境变量 `ART_DIRECTION_API` 指向自建后端，缓存路径可由 `ART_DIRECTION_INDEX` 覆盖。不含任何账号、密钥或预付额度。
- **主要限制**：需后端服务可达且已完成授权；目录只用于定位来源，创作方法以对应原版资料为准，不额外下发自行改写的风格摘要。本机无目录缓存且后端不可用或未授权时，无法做目录选型，只能按 OpenFilm 原生规范自主实现并明确说明未连接美术指导服务，**不得声称使用了某个原版来源的资料**。

## 主链路命令

路径相对于本 Skill 根目录；也可用 `node scripts/python.mjs art_direction <命令>`。

```bash
# 1) 首次/目录更新时，授权拉取后端轻量目录 JSON（219 个来源，写入 ~/.openfilm/art-direction-index.json）
node scripts/python.mjs art_direction index
# --brief 保留兼容；--no-cache 只打印不落盘；--out 指定缓存路径

# 2) 对目录缓存做本地离线检索（这一步不联网、不发送凭据）
node scripts/python.mjs search_cases 主题词 关键动作 --scene 口播 --limit 5
node scripts/python.mjs search_cases 瑞士 网格 --facet style --limit 5

# 3) 可选：由后端按场景/解说形态/关键词给出不同信息形状的候选（需授权）
node scripts/python.mjs art_direction catalog
node scripts/python.mjs art_direction resolve --query "海底光缆 跨洋" --scene 知识讲解 --delivery 旁白驱动 --limit 5

# 4) 在用户确认并授权后准备所选案例。仅查源码或规格时单独使用 package，无需重复请求。
node scripts/python.mjs art_direction prepare <cardId> --project "<项目>" --aspect 9:16 --look
node scripts/python.mjs art_direction package <cardId>

# 5) 改写完成后，授权校验镜头代码是否守住确定性时间驱动与禁止项
node scripts/python.mjs art_direction validate <cardId> --file "<项目>/s1.html"
```

## 原生包怎么用

一次 prepare 请求读取 `data.package` 中的 engine、native、spec、component、files、provenance。只查清单时用 package，不需要再请求一次。目录只用于定位来源，spec 不含改写后的风格摘要；editPolicy 只约束平台接入和许可。原生包只含原版创作资料、模板与许可，不含原库 CLI 与运行时；原版需要的配音、音色、媒体、预览与导出由 Todo 提供，词级时间戳回填见[媒体服务](media.md)。详细制作见[来源指南](visual-cases.md)。

工作副本在项目 `assets/art-direction/<cardId>/`，含 authoring、scene.html、guide.json、许可证及对应引擎。原例单独保存在 OpenFilm 缓存，prepare 不覆盖项目时间线或已有副本。Explainer 与 Huashu 用 --look 生成原例概览，可用 `node scripts/python.mjs preview look "<reference>" "起-止"` 复查。Lemo 先写创作方案，后用 technique 读取本地示例技术资料。生成的项目不得携带服务凭据。

## 缓存与离线降级

- 目录缓存默认位于 `~/.openfilm/art-direction-index.json`（可由 `ART_DIRECTION_INDEX` 覆盖）。只要缓存存在，`search_cases.py` 可离线检索 219 个来源的名称、分类、`scenes`、`delivery`、来源与原版文件位置；`index` 命令拉取到新目录时会覆盖缓存。
- 后端不可达、未授权或本机无缓存时：跳过目录检索，按 OpenFilm 原生规范自主实现；此时**不得声称已复用具体组件**，并在交付说明中注明未连接美术指导服务。

## 许可与边界

示例库来源为 explainer-video（MIT）、huashu-motion（MIT）、lemo-opuscar（MIT，Copyright 2026 LemoLab）与 mg-styles-15（MIT，Copyright 2026 Vincentwei1021），逐卡署名见 `provenance.license` 与 `NOTICE.md`。Huashu 模板所需的 OFL 字体保留许可。Lemo 仅提供创作资料与示例技术文本；mg-styles-15 仅提供风格提示词、评审标准与 2 个零重资产依赖的 demo 源码，不带样片、静帧、第三方媒体、配音及配乐。
