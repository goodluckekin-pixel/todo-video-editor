# 图度 Gateway 素材服务

### 看服务端开放了哪些媒体能力

```bash
python scripts/service.py models
```

直接读取 `https://api.chutuhao.com/api/v1/studio/capabilities`，列出服务端当前下发的 verbs 与 models。不启动 Studio，不依赖插件，也不写死模型列表——服务端下发什么就显示什么。每个 verb 的调用参数见下方速查表。

### 生成素材与镜头画面

**产出的媒体下载到 `assets/`，由 `film.html` 中的原生 clip 组织。** 生成的图片和视频可以直接作为完整镜头，也可以与代码动效混合；纯媒体剪辑不需要额外编写 `frame(t)` 页面。仅自定义代码镜头遵循 OpenFilm 的 `frame(t)` 和一镜一页规范。根据用户需求自主选择表现形式。

两个参数概念不要混：
- `--model` 是生成引擎，如 `doubao-seed-tts-3.0`（火山豆包语音 3.0）；可省略，省略时由服务端选默认。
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
python scripts/service.py get tts --text "你好" --voice "multi_female_tuanzi_v3_uranus_bigtts"
```

**关于 `voice` verb**：`voice` 是**查询接口**，走网关的 `/studio/voices`，不是生成作业——所以 `get voice` 不需要 `--model`、不提交 `/studio/jobs`。早期把它当作业提交会报 `HTTP 400: 平台还不支持 verb="voice"`，那是调用方式错了，现已修正为直接查询音色列表。

在项目目录内运行：

```bash
python scripts/service.py get tts --text "你好" --voice "multi_female_tuanzi_v3_uranus_bigtts" --out assets/audio/vo/test.mp3
python scripts/service.py get music --prompt "科技感背景音乐" --sec 15 --out assets/audio/music/bgm.mp3
python scripts/service.py get sfx --prompt "清脆提示音" --sec 2 --out assets/audio/sfx/tip.mp3
python scripts/service.py get image --prompt "产品海报" --ratio 16:9 --out assets/image/poster.png
```

如果不在项目目录：

```bash
python scripts/service.py get --project "C:/.../项目" tts --text "你好" --voice "multi_female_tuanzi_v3_uranus_bigtts"
```

脚本直连固定服务的 Studio Gateway：POST `/studio/jobs` 提交作业（用 `client_request_id` 保证幂等），GET `/jobs/{id}?wait=1` 轮询，下载结果到项目的 `assets/`。TTS 还会把逐词结果整理成 OpenFilm 期望的 VTT（一句一个 cue、句内时间戳标记）。

不经过 OpenFilm 插件宿主，所以没有音色路由误判、静态 models 缺失或插件宿主被清理的问题。OpenFilm 仍负责把 `assets/` 里的素材接入工程、预览与渲染。

