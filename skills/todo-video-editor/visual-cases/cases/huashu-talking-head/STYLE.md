# 口播包装与词级花字 · STYLE

来源：huashu-motion 0.6.1 `templates/talking-head`（MIT，原作者 alchaincyf / 花叔）。已剥离原模板的 `talk.mp4` 与 `<audio id="om-voice">`，用纯代码人像剪影示意讲话者区域，使避让逻辑与词级锚定在离线状态下可运行、可采样。

## 视觉设计

- 暖米色底 `#E8E0D2` + 深墨字 `#17140F` + 陶土橙强调 `#D9653B`；名牌白底带竖色条，数字卡浅桃底，花字明黄荧光笔块，章节卡深底白字。
- 字号随画幅自适应：`--u` 在 1080p 横屏为 1px，竖屏按宽度放大 1.22 倍，同一份文件同时适配 16:9 与 9:16。
- 人像避让：`subjectX / subjectW / subjectTop / subjectBottom` 描述人物占位，算法据此比较左右剩余空间，把卡片放到宽的一侧、花字放到另一侧或头顶/脸下，保证包装不压脸。

## 时间轴与镜头语言

- 0.0–0.3s：角标 `AI 编程实录` 从上方轻落，带呼吸小圆点。
- 0.55s（`林一`）：名牌入场，竖色条纵向展开，姓名与身份逐行上推；约 3.4s 后退出。
- 4.15s（`二十`）：数字卡入场，数字从 0 滚动至 20 并在读词后 0.35s 落定，避免数字先于语音出现。
- 7.70s（`代码`）：花字「一行代码没写」微倾入场，荧光笔块横向刷出，单字错峰弹起。
- 9.55s（`先想清楚`）：章节卡 `PART 01` 出场，深色卡片在任意实拍背景上都可读。
- 包装节奏克制：每约 3–4 秒才出现一个元素，同一槽位新元素到来时旧元素先离场，不叠压。

## 动作机制

- GSAP `paused timeline` 驱动，所有元素使用 `transform`（`xPercent / y / scale / rotation`）与 `opacity`；`OM.spring()` 提供闭式弹簧曲线，任意时刻跳转结果一致。
- 词级锚定：`#om-cues` 提供词的 `start / end`，`OM.cue()` 与跨词短语匹配把每个包装元素落到读到的那个词上，找不到词时退回秒数 `at`；`lead=0.25s` 提前起势，让动作在词落地时刚好停稳。
- `window.seekTo(t)` 调用 `tl.time(t)` 实现确定性采样；无 `Math.random()` / `Date.now()`。

## 迁移到 OpenFilm

- 口播视频作为底层原生 clip、音频作为时间轴 audio clip、字幕为同名 VTT；页面本身不发声、不画字幕。
- 只迁移 `#pack` 包装层、`SLOT` 避让布局、`when()` 锚定与 `enter()/leave()` 动效；把 `OM.cue()` 换成时间轴的词级时间数据。
- 需要透明叠层时设 `transparent=true`，货品/人像层会移除，只留包装层（原工作流的 ProRes 4444 透明导出由本机剪辑链路承担）。
- 手机实拍常为 HDR，接入前先转为 SDR，避免颜色偏移。

## 许可摘要

源码 MIT 授权（原作者 alchaincyf / 花叔，见随包 `LICENSE` 文件）；GSAP 3.14.2 使用 Standard no-charge License（`demo/vendor/GSAP-LICENSE.html`）；Noto Sans SC、Inter 字体为 SIL OFL 1.1（`demo/assets/fonts/OFL.txt` 与 `LICENSES.md`）。
