#!/usr/bin/env python3
"""Import huashu-motion 0.6.1 template grammar/implementation into visual-cases.

Keeps style descriptors and key implementation code, removes bundled fonts,
screenshots and duplicated vendor copies. Shared runtime lives in
visual-cases/shared/ so every case references one copy.
"""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "todo-video-editor"
VISUAL = SKILL / "visual-cases"
SHARED = VISUAL / "shared"
CASES = VISUAL / "cases"
SRC = Path("C:/Users/李以健/Downloads/huashu-motion-main/huashu-motion-main")

HUASHU_NOTE = (
    "改编自 alchaincyf/huashu-motion 0.6.1（MIT，Copyright 2026 alchaincyf）；"
    "底层 runtime/clip 与 art-motion 引擎源自 huashu-art-motion（MIT，见 visual-cases/shared/clip/LICENSE 与 NOTICE.md）；"
    "GSAP 3.14.2 按 GSAP Standard no-charge License 随附。字体不随包分发，运行时回落系统字体。"
)

STATION = "06-huashu-motion"
STATION_ZH = "运动语言与片型（huashu-motion）"

# 每个模板的设计语法卡：信息形状 → 视觉语法 → 运动语法 → 使用/禁忌 → 最小机制
CARDS = {
    "blank": {
        "name": "通用开场与大数字卡",
        "nameEn": "Blank / Generic Opener & Stat Card",
        "tagline": "眉题、逐字升起的主标题、强调横线、副标题，随后切到巨型数字卡；一套可改变量的通用开场骨架。",
        "infoShape": "观点 / 单一数字 / 开场",
        "visualSyntax": "纸感浅底 + 左对齐大留白 + 巨型字重对比 + 单色强调横线",
        "motionSyntax": "逐字遮罩升起（expo.out）→ 横线展开 → 副标题淡入 → 数字滚动计数 → 收尾停留",
        "useWhen": "需要快速起一个可编辑的通用开场，或用一个大数字建立记忆点",
        "avoidWhen": "叙事本身需要具体场景、空间关系或人物表演时，不要停在通用版式",
        "antiPatterns": "不要把固定页眉、章节号、进度条当作默认装饰；不要把通用模板当成最终视觉方案",
        "mechanism": "data-composition-variables 声明默认变量；GSAP paused timeline 的 scene:* 标签切分场景；DUR 由 timeline 长度决定",
        "bestFor": ["开场与收尾骨架", "单一数字强调", "可编辑变量演示"],
        "tech": ["HTML/CSS", "GSAP paused timeline", "OM.vars()", "CSS custom properties"],
        "duration": 7.9,
        "supports": ["16:9"],
        "palette": ["#f3eee4", "#d9480f", "#1d1b18"],
        "scenes": "scene:title（0s 逐字标题与横线）→ scene:stat（3.4s 数字计数）→ scene:end（6.3s 收尾停留）",
    },
    "keynote-ui": {
        "name": "发布会式界面演示",
        "nameEn": "Keynote UI / Product Launch Deck",
        "tagline": "大字标题 + 产品截图卡 + 要点标注，按发布会节奏一页一页推进；适合把界面功能讲得像一场演示。",
        "infoShape": "功能清单 / 产品界面 / 演示",
        "visualSyntax": "大号无衬线标题 + 高对比留白 + 界面卡片投影 + 局部高亮框",
        "motionSyntax": "标题定帧 → 界面卡上浮 → 镜头推近标注区域 → 要点逐条落位",
        "useWhen": "讲产品功能、界面流程、发布要点，需要观众看清某个具体区域",
        "avoidWhen": "没有真实界面可展示，或信息本质是连续机制时，不要硬套截图卡",
        "antiPatterns": "不要用同一张截图连续换配色充当多个镜头；不要同时高亮超过一个焦点",
        "mechanism": "t2_keynote_ui grammar 按 cues 的 at 切页；shotImage 变量控制界面图，标注区域由 spec 声明",
        "bestFor": ["产品发布", "功能讲解", "界面导览"],
        "tech": ["Canvas 2D", "CLIP grammar engine", "GSAP paused timeline", "JSON cues"],
        "duration": 10,
        "supports": ["16:9"],
        "palette": ["#FFFFFF", "#111111", "#2563EB"],
        "scenes": "标题页 → 界面卡入场 → 局部推近 → 要点标注 → 收束",
    },
    "kinetic-type": {
        "name": "动态文字：字就是演员",
        "nameEn": "Kinetic Typography",
        "tagline": "一个 cue 一页，主词砸进来、辅句从槽里升起，色带擦除换页，进度轨数清清单，最后荧光笔刷出关键词。",
        "infoShape": "清单 / 阶段 / 一句话结论",
        "visualSyntax": "整版纯色块逐页轮换 + 巨型主词 + 左上阶段标签 + 进度轨与巨型序号",
        "motionSyntax": "主词砸入（expo.out）→ 辅句升起 → 色带在 at 前 0.3s 擦除换页 → 荧光笔扫过收尾词",
        "useWhen": "3 个理由、3 个步骤、3 个阶段，或需要一句强收束的观点",
        "avoidWhen": "需要连续空间关系、复杂数据或人物表演时",
        "antiPatterns": "不要每页只换配色却沿用同一无关版式；不要给每个词都加动画",
        "mechanism": "y5_kinetic_type grammar；at 决定砸入帧，word 锚定口播词；两个以上 point 页自动画进度轨",
        "bestFor": ["清单与阶段", "章节卡与开场", "一句话收束", "单一数字"],
        "tech": ["Canvas 2D", "CLIP grammar engine", "GSAP paused timeline", "JSON cues"],
        "duration": 8,
        "supports": ["16:9", "9:16"],
        "palette": ["#FFD23F", "#FF5A36", "#14213D", "#F4EFE6"],
        "scenes": "title → item-1 → item-2 → item-3 → highlight-1",
    },
    "kurzgesagt": {
        "name": "扁平矢量科普鸟",
        "nameEn": "Kurzgesagt-Style Flat Science",
        "tagline": "无描边、双色分面、柔光背景的扁平鸟类角色，把抽象科学概念变成可跟随的图形角色与场景。",
        "infoShape": "科普概念 / 角色讲解 / 因果机制",
        "visualSyntax": "无描边双色分面 + 高饱和撞色 + 柔光渐变背景 + 圆形几何角色",
        "motionSyntax": "角色姿态快切 + 图形元素弹性出入 + 场景横向推移 + 关键点停顿",
        "useWhen": "面向大众的科普、宇宙/生物/系统类抽象概念，需要一个可爱的引导角色",
        "avoidWhen": "严肃财经、真实产品演示或需要写实空间感的题材",
        "antiPatterns": "不要只借配色却丢掉双色分面与角色视线；不要让角色全程无意义晃动",
        "mechanism": "y1_kurzgesagt grammar + TOON 扁平分面绘制；cues 的 at / word 驱动角色与场景切换",
        "bestFor": ["大众科普", "抽象机制可视化", "角色陪伴讲解"],
        "tech": ["Canvas 2D", "CLIP grammar engine", "TOON flat shapes", "GSAP paused timeline"],
        "duration": 12,
        "supports": ["16:9", "9:16"],
        "palette": ["#1B1B3A", "#FFC43D", "#24B8B8", "#EF476F"],
        "scenes": "角色建立 → 概念图形化 → 因果推演 → 反差收束",
    },
    "math-3b1b": {
        "name": "黑板推导式数学讲解",
        "nameEn": "3b1b-Style Math Chalkboard",
        "tagline": "深色黑板、粉笔线条、公式逐步书写与几何图形同步变形，让推导过程本身成为画面。",
        "infoShape": "数学推导 / 几何关系 / 算法原理",
        "visualSyntax": "深墨底 + 细粉笔线 + 手写感公式 + 坐标系与单位网格",
        "motionSyntax": "线条逐笔生长 → 图形连续变形 → 公式按步骤显影 → 关键结论描亮",
        "useWhen": "需要展示推导步骤、几何变换、函数或算法为何成立",
        "avoidWhen": "只给结论不需要过程，或受众不适合公式时",
        "antiPatterns": "不要把公式当静态贴图；不要让图形变化与讲解步骤脱节",
        "mechanism": "t1_3b1b grammar；cues 定义推导步骤，粉笔描边按路径进度由 t 决定",
        "bestFor": ["数学与几何", "算法原理", "逐步推导"],
        "tech": ["Canvas 2D", "CLIP grammar engine", "GSAP paused timeline", "JSON cues"],
        "duration": 12,
        "supports": ["16:9"],
        "palette": ["#0E141B", "#F2F0E6", "#59C3C3", "#E5A93C"],
        "scenes": "问题提出 → 坐标/图形建立 → 逐步推导 → 结论描亮",
    },
    "object-3d": {
        "name": "三维物体在产品空间中旋转",
        "nameEn": "3D Object in Product Space",
        "tagline": "把界面/物体放进有景深的三维空间，用缓慢 turntable 旋转与镜头视差建立产品质感。",
        "infoShape": "产品实体 / 空间关系 / 质感展示",
        "visualSyntax": "三维透视 + 柔和环境光 + 物体表面材质 + 悬浮注释气泡",
        "motionSyntax": "turntable 缓转 + 镜头推拉视差 + 注释浮入 + 收尾定格",
        "useWhen": "需要让观众感到一个物体真实存在、有厚度与材质",
        "avoidWhen": "纯文字、纯数据或没有三维价值的内容；WebGL 性能受限时慎用",
        "antiPatterns": "不要为了三维而三维；不要让镜头旋转快到看不清主体",
        "mechanism": "OM + OM.three + gsap paused timeline；WebGL 需 preserveDrawingBuffer:true 并在 resolve 前 readPixels 同步",
        "bestFor": ["产品展示", "硬件结构", "空间质感"],
        "tech": ["Three.js", "WebGL", "GSAP paused timeline", "OM.vars()"],
        "duration": 8,
        "supports": ["16:9"],
        "palette": ["#F4F3EF", "#1D1B18", "#D9480F"],
        "scenes": "场景建立 → 物体入场 → 缓转与注释 → 收尾定格",
    },
    "storytime": {
        "name": "故事型极简角色讲述",
        "nameEn": "Storytime / Minimal Speaker",
        "tagline": "极简几何讲述者在小空间里对镜头说话，姿势快切后定住，笑点靠反应特写与插入镜头。",
        "infoShape": "故事 / 观点讲述 / 反应笑点",
        "visualSyntax": "简洁室内空间 + 中性几何讲述者 + 对话气泡 + 插入镜头",
        "motionSyntax": "0.1s 姿势快切后定住 → 反应特写留静默 → 插入镜头切走再切回",
        "useWhen": "第一人称讲故事、段子式观点、需要人物反应制造节奏",
        "avoidWhen": "严肃纪录片或需要具体真实人物辨识度的题材",
        "antiPatterns": "不要让角色持续微动；反应特写后不要急着填满静默",
        "mechanism": "y4_storytime grammar；TOON.speaker 为通用中性几何角色（已替换原扩展形象），reaction 特写锚定在 punch word 之后",
        "bestFor": ["故事叙述", "观点段子", "反应特写"],
        "tech": ["Canvas 2D", "CLIP grammar engine", "TOON.speaker", "GSAP paused timeline"],
        "duration": 12,
        "supports": ["16:9", "9:16"],
        "palette": ["#F5EFE6", "#2B2B2B", "#E07A5F"],
        "scenes": "讲述者入画 → 姿势快切 → 反应特写 → 插入镜头 → 回切收束",
    },
    "ui-space": {
        "name": "界面放进三维空间",
        "nameEn": "UI in Space",
        "tagline": "把平面界面抬进有景深的空间，用倾斜、推近与分层浮出讲清界面之间的关系。",
        "infoShape": "界面关系 / 信息层级 / 产品架构",
        "visualSyntax": "空间透视 + 多层界面卡片 + 柔和投影 + 焦点高亮",
        "motionSyntax": "平面抬起倾斜 → 镜头推近 → 次级卡片分层浮出 → 焦点定格",
        "useWhen": "需要解释多个界面、模块或信息层级如何组织",
        "avoidWhen": "只有一个界面需要看清细节时，直接给平面特写更有效",
        "antiPatterns": "不要同时倾斜过多卡片导致文字不可读；不要遮挡字幕安全区",
        "mechanism": "OM + OM.three + gsap paused timeline；screen 变量可替换为当前项目的界面图",
        "bestFor": ["产品架构", "界面层级", "空间隐喻"],
        "tech": ["Three.js", "WebGL", "GSAP paused timeline", "OM.vars()"],
        "duration": 8,
        "supports": ["16:9"],
        "palette": ["#EEF0F4", "#1E293B", "#3B82F6"],
        "scenes": "平面界面 → 抬升入空间 → 分层展开 → 焦点推近",
    },
    "vox-collage": {
        "name": "Vox 式剪报拼贴",
        "nameEn": "Vox-Style Collage Desk",
        "tagline": "纸张、剪报、图表与手写标注在同一张桌面上拼贴、滑入、叠压，用实体材料感组织证据。",
        "infoShape": "证据拼贴 / 新闻解读 / 多来源对照",
        "visualSyntax": "纸纹桌面 + 剪报边缘与投影 + 手写圈注 + 多材质叠压",
        "motionSyntax": "素材从画外滑入 → 叠压定位 → 胶带/圈注落下 → 镜头轻微平移",
        "useWhen": "需要把多份材料、截图或数据并置比较，营造调查与解谜感",
        "avoidWhen": "只有单一信息源，或需要干净极简的呈现",
        "antiPatterns": "不要让素材堆满画幅；不要把拼贴当作无意义的装饰层",
        "mechanism": "y2_vox grammar；image1 / image2 变量可清空，collage lib 负责纸张阴影与滑入",
        "bestFor": ["调查解读", "多源对照", "证据罗列"],
        "tech": ["Canvas 2D", "CLIP grammar engine", "collage/paint lib", "GSAP paused timeline"],
        "duration": 11,
        "supports": ["16:9", "9:16"],
        "palette": ["#F2ECE1", "#1A1A1A", "#D6453D", "#2A6F97"],
        "scenes": "桌面建立 → 剪报滑入 → 圈注与叠压 → 镜头平移收束",
    },
    "whiteboard": {
        "name": "白板手绘讲解",
        "nameEn": "Whiteboard Hand-Drawn",
        "tagline": "白底马克笔逐笔绘制，边讲边画关系图与流程，靠笔迹生长把观众带进推导过程。",
        "infoShape": "流程 / 关系图 / 边讲边画",
        "visualSyntax": "纯白底 + 粗黑马克笔线条 + 少量强调色 + 手绘不规整感",
        "motionSyntax": "线条按路径逐笔生长 → 方框与箭头落定 → 关键词圈出 → 局部擦除重画",
        "useWhen": "需要让观众看着一个结构或流程被一步步建立起来",
        "avoidWhen": "信息已成定论只需快速给出，或画面需要复杂质感",
        "antiPatterns": "不要一次铺满全部线条；不要混入与笔迹无关的精致特效",
        "mechanism": "y3_whiteboard grammar；cues 的 offset 约 0.5s 让笔迹晚于短语起点，制造边讲边画感",
        "bestFor": ["流程拆解", "关系图", "教学推导"],
        "tech": ["Canvas 2D", "CLIP grammar engine", "paint lib", "GSAP paused timeline"],
        "duration": 10,
        "supports": ["16:9", "9:16"],
        "palette": ["#FFFFFF", "#171717", "#E63946", "#2A9D8F"],
        "scenes": "空白板 → 主体框 → 箭头关系 → 强调圈注 → 收束",
    },
}


def copy_shared() -> None:
    if SHARED.exists():
        shutil.rmtree(SHARED)
    SHARED.mkdir(parents=True)

    def cp(src: Path, dst: Path) -> None:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)

    cp(SRC / "examples/showcase/vendor/gsap.min.js", SHARED / "gsap.min.js")
    cp(SRC / "templates/blank/vendor/GSAP-LICENSE.txt", SHARED / "GSAP-LICENSE.txt")
    cp(SRC / "templates/blank/vendor/GSAP-LICENSE.html", SHARED / "GSAP-LICENSE.html")
    # Offline adaptation of OM.vars(): fall back to declared defaults when no
    # om studio/engine is present. Derived from the source om.js so reruns are
    # reproducible even after the old case-local vendor copies are slimmed.
    om_text = (SRC / "runtime/om.js").read_text(encoding="utf-8")
    old_vars = "    const v = { ...(eng ? eng.variables() : alias ? alias() : {}) };"
    new_vars = """    let decl0 = [];
    try { decl0 = JSON.parse(document.documentElement.getAttribute('data-composition-variables') || '[]'); } catch (e) { decl0 = []; }
    const defaults = {};
    for (const d of decl0) if (d && d.id) defaults[d.id] = d.default;
    const v = { ...defaults, ...(eng ? eng.variables() : alias ? alias() : {}) };"""
    assert old_vars in om_text, "om.js OM.vars signature changed"
    (SHARED / "om.js").write_text(om_text.replace(old_vars, new_vars, 1), encoding="utf-8")
    cp(SRC / "runtime/three/om-three.js", SHARED / "om-three.js")
    cp(SRC / "runtime/three/three.min.js", SHARED / "three.min.js")
    cp(SRC / "fonts/OFL.txt", SHARED / "OFL.txt")
    cp(SRC / "fonts/LICENSES.md", SHARED / "LICENSES.md")

    clip_src = SRC / "runtime/clip"
    for p in clip_src.rglob("*"):
        if p.is_file() and "test" not in p.parts:
            cp(p, SHARED / "clip" / p.relative_to(clip_src))

    art_src = SRC / "examples/showcase/vendor/art-motion"
    for p in art_src.rglob("*"):
        if p.is_file():
            cp(p, SHARED / "art-motion" / p.relative_to(art_src))

    # Replace the non-MIT "bean Huashu" character drawing with a neutral geometric
    # speaker so storytime's grammar and shot logic remain usable without the
    # restricted character design.
    toon = SHARED / "clip/lib/toon.js"
    text = toon.read_text(encoding="utf-8")
    start = text.index("// ---------- 豆子花叔")
    end = text.index("// ---------- pose-to-pose")
    text = text[:start] + """// ---------- 中性几何讲述者（通用角色，无特定人物识别特征） ----------
const LINE = '#202337';
TOON.POSES = {
  rest:  {l:[-.93,-.68],r:[.93,-.68]},
  talk:  {l:[-1.15,-1.12],r:[1.12,-1.35]},
  point: {l:[-.94,-.82],r:[1.6,-1.62]},
  type:  {l:[.55,-.68],r:[1.22,-.69]},
  stiff: {l:[-.79,-.61],r:[.79,-.61]},
  shrug: {l:[-1.26,-1.6],r:[1.26,-1.6]}
};
TOON.speaker = (c, {x,y,s,pose,expr,mouth,blink,squash=1,bob=0,tilt=0}) => {
  const ink='#202337', skin='#ffcd95', coat='#257e87', headY=y-2.08*s*squash+bob;
  c.save(); c.translate(x,y); c.scale(s,s);
  c.lineCap='round'; c.lineWidth=.033; c.strokeStyle=ink;
  function oval(x,y,w,h,fill,outline=true) {
    c.beginPath(); c.ellipse(x,y,w,h,0,0,Math.PI*2); c.fillStyle=fill; c.fill();
    if(outline) c.stroke();
  }
  oval(0,-.6,.77,.92,coat);
  for(const [side,[u,v]] of [[-1,pose.l],[1,pose.r]]) {
    c.beginPath(); c.moveTo(side*.49,-1.05);
    c.quadraticCurveTo(side*1.05,-.55,u,v);
    c.lineWidth=.32; c.stroke(); c.lineWidth=.25; c.strokeStyle=coat; c.stroke();
    c.lineWidth=.033; c.strokeStyle=ink; oval(u,v,.16,.16,skin);
  }
  c.translate(0,(headY-y)/s); c.rotate(tilt); c.scale(1/squash,squash);
  oval(0,0,.88,.87,skin);
  c.beginPath(); c.moveTo(-.86,-.1); c.bezierCurveTo(-1.1,-1.08,.58,-1.28,.87,-.28);
  c.quadraticCurveTo(.17,-.65,-.86,-.1); c.fillStyle=ink; c.fill();
  for (const side of [-1,1]) {
    oval(.28*side,.02,.065,blink ? .013:.105,ink,false);
    oval(.48*side,.22,.115,.048,'#f49778',false);
  }
  if (mouth) oval(0,.32,.13,.055*mouth,ink,false);
  else {
    c.beginPath(); c.moveTo(-.13,.32);
    c.quadraticCurveTo(0,expr==='worry' ? .17:expr==='blank' ? .32:.46,.13,.32); c.stroke();
  }
  c.restore();
  return {head:[x,headY]};
};
""" + text[end:]
    text = text.replace("故事型（storytime）极简角色「豆子花叔」", "故事型（storytime）中性几何讲述者")
    toon.write_text(text, encoding="utf-8")

    story = SHARED / "clip/grammars/y4_storytime.js"
    s = story.read_text(encoding="utf-8").replace("TOON.bean(", "TOON.speaker(")
    s = s.replace("豆子花叔", "中性几何讲述者")
    story.write_text(s, encoding="utf-8")


def defaults_from_html(html: str) -> dict[str, object]:
    m = re.search(r"data-composition-variables='([^']+)'", html, re.S)
    if not m:
        return {}
    out = {}
    for item in json.loads(m.group(1)):
        if isinstance(item, dict) and "id" in item:
            out[item["id"]] = item.get("default", "")
    return out


def types_from_html(html: str) -> dict[str, str]:
    m = re.search(r"data-composition-variables='([^']+)'", html, re.S)
    if not m:
        return {}
    return {i["id"]: i.get("type", "string") for i in json.loads(m.group(1))
            if isinstance(i, dict) and "id" in i}


def fill_clip_spec(html: str, defaults: dict[str, object]) -> str:
    m = re.search(r'(<script type="application/json" id="clip-spec">)(.*?)(</script>)', html, re.S)
    if not m:
        return html
    spec = m.group(2)
    types = types_from_html(html)

    def repl(match: re.Match) -> str:
        expr = match.group(1).strip()
        as_json = expr.endswith("|json")
        key = expr[:-5].strip() if as_json else expr
        val = defaults.get(key, "")
        if as_json:
            try:
                parsed = json.loads(str(val))
            except Exception:
                parsed = str(val)
            return json.dumps(parsed, ensure_ascii=False)
        if types.get(key) in ("number", "boolean"):
            try:
                return json.dumps(json.loads(str(val)), ensure_ascii=False)
            except Exception:
                pass
        return json.dumps(str(val), ensure_ascii=False)

    spec = re.sub(r'"\{\{\s*([^}]+?)\s*\}\}"', repl, spec)
    try:
        json.loads(spec)
    except Exception as e:
        raise ValueError(f"invalid clip-spec after fill: {e}\n{spec[:400]}")
    return html[:m.start(2)] + spec + html[m.end(2):]


def clean_html(html: str, default_duration: float, timeline_id: str = "film") -> str:
    defaults = defaults_from_html(html)
    # Shared runtime paths (one copy for the whole library).
    html = html.replace('src="vendor/', 'src="../../../shared/')
    # Drop bundled font faces; system font stack is used instead.
    html = re.sub(r'<style id="om-fonts">.*?</style>\s*', '', html, flags=re.S)
    html = re.sub(r'(?m)^\s*@font-face\s*\{[^}]*\}\s*$', '', html)
    html = re.sub(r'<link[^>]+(?:woff|fonts)[^>]*>\s*', '', html, flags=re.I)
    html = html.replace('"Noto Sans SC", sans-serif',
                        '"Noto Sans SC", "PingFang SC", "Microsoft YaHei", sans-serif')
    html = html.replace('"Inter", sans-serif',
                        '"Inter", "PingFang SC", "Microsoft YaHei", sans-serif')
    html = html.replace('"Noto Sans SC"', '"Noto Sans SC", "PingFang SC", "Microsoft YaHei"')
    # Strip audio/subtitle elements: OpenFilm timeline owns sound and VTT.
    html = re.sub(r'<audio\b[^>]*>.*?</audio>\s*', '', html, flags=re.S | re.I)
    html = re.sub(r'<track\b[^>]*>\s*', '', html, flags=re.I)
    # External raster assets are not shipped; templates fall back to code drawing.
    for key, val in list(defaults.items()):
        if isinstance(val, str) and re.search(r'assets/[^"\']+\.(?:jpg|jpeg|png)', val, re.I):
            html = html.replace(json.dumps(val), '""').replace(f'"{val}"', '""')
    # Neutralize in-frame branding.
    html = html.replace("made with <b>huashu-motion</b>", "一句话，变成会动的画面")
    html = html.replace("data-var-text=\"title\">huashu-motion<", "data-var-text=\"title\">产品展示<")
    html = re.sub(r"<title>[^<]*</title>", "<title>视觉案例 · 关键实现</title>", html)
    # Deterministic timeline container.
    if "OM." in html and 'src="../../../shared/om.js"' not in html:
        html = html.replace('<script src="../../../shared/gsap.min.js"></script>',
                            '<script src="../../../shared/gsap.min.js"></script>\n<script src="../../../shared/om.js"></script>', 1)
    # Fonts are not bundled; prevent art-motion boot from loading missing woff files.
    html = re.sub(r"window\.FONT_FACES\s*=\s*\[.*?\]\.map\([^;]+;", "window.FONT_FACES = [];", html, flags=re.S)
    if "window.__timelines" not in html:
        html = html.replace("<script", "<script>window.__timelines = window.__timelines || {};</script>\n<script", 1)
    else:
        html = html.replace("window.__timelines['film'] = tl;",
                            "window.__timelines = window.__timelines || {};\n  window.__timelines['film'] = tl;", 1)
    html = fill_clip_spec(html, defaults)
    is_clip = "CLIP.mount" in html
    bridge = f"""
<script>
  window.DUR = {float(default_duration)};
  window.seekTo = (t) => {{
    const tl = window.__timelines && window.__timelines['{timeline_id}'];
    if (tl) tl.time(Math.max(0, Math.min(window.DUR, Number(t) || 0)));
  }};
  window.READY = false;
  if (window.CLIP && CLIP.booted) CLIP.booted.then(() => {{ window.READY = true; }});
  else window.READY = true;
</script>
"""
    if is_clip:
        pass
    html = html.replace("</body>", bridge + "</body>")
    return html


def write_style_files(slug: str, card: dict) -> None:
    cid = "huashu-" + slug
    base = CASES / cid
    (base / "demo").mkdir(parents=True, exist_ok=True)
    meta = {
        "id": cid,
        "station": STATION,
        "stationTitleEn": "Motion Language & Video Types",
        "stationTitleZh": STATION_ZH,
        "titleEn": card["nameEn"],
        "titleZh": card["name"],
        "taglineZh": card["tagline"],
        "palette": card["palette"],
        "bestForZh": card["bestFor"],
        "duration": card["duration"],
        "supports": card["supports"],
        "tech": card["tech"],
        "source": "https://github.com/alchaincyf/huashu-motion",
        "licenseNote": HUASHU_NOTE,
        "grammar": {
            "informationShape": card["infoShape"],
            "visualSyntax": card["visualSyntax"],
            "motionSyntax": card["motionSyntax"],
            "useWhen": card["useWhen"],
            "avoidWhen": card["avoidWhen"],
            "antiPatterns": card["antiPatterns"],
            "minimalMechanism": card["mechanism"],
        },
    }
    (base / "style.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    g = meta["grammar"]
    md = f"""# {card['name']}（{card['nameEn']}）

## 设计语法卡

| 维度 | 内容 |
| --- | --- |
| 信息形状 | {g['informationShape']} |
| 视觉语法 | {g['visualSyntax']} |
| 运动语法 | {g['motionSyntax']} |
| 适用时机 | {g['useWhen']} |
| 不适用 | {g['avoidWhen']} |
| 反模式 | {g['antiPatterns']} |
| 最小机制 | {g['minimalMechanism']} |

## 风格与分镜

{card['tagline']}

场景结构：{card['scenes']}。

设计意图按「信息形状 × 产品气质」迁移，而不是照搬本案例文案、配色或造型。配色仅作起点，实际创作应按内容重定。

## 关键实现

入口：`demo/index.html`。共用的 GSAP、OM、clip grammar / lib 与 art-motion 引擎位于 `visual-cases/shared/`，本案例只保留自己的页面实现与 `#clip-spec`（或 `data-composition-variables`）。

时间桥接：`window.__timelines`、`window.DUR`、`window.seekTo(t)`、`window.READY`。画面只依赖 `t`，同一 `t` 必须同画面；页面无声音与字幕，声音由 OpenFilm 时间轴 audio clip 承载，字幕由同名 VTT 承载。

WebGL 案例（`object-3d`、`ui-space`）须以 `preserveDrawingBuffer: true` 创建上下文，并在 `frame` 的 Promise resolve 前用 `gl.readPixels` 同步。

## 许可与精简

{HUASHU_NOTE}

字体与大尺寸位图素材未随案例分发；运行时回落系统字体，需要真实界面图时由项目素材替换。
"""
    (base / "STYLE.md").write_text(md, encoding="utf-8")


def import_templates() -> None:
    for slug, card in CARDS.items():
        src_html = SRC / "templates" / slug / "index.html"
        cid = "huashu-" + slug
        base = CASES / cid
        html = clean_html(src_html.read_text(encoding="utf-8"), card["duration"])
        (base / "demo").mkdir(parents=True, exist_ok=True)
        (base / "demo/index.html").write_text(html, encoding="utf-8")
        write_style_files(slug, card)
        print("imported", cid, len(html), "bytes")


def slim_existing() -> None:
    for cid, dur, tl_id in (
        ("huashu-talking-head", 12, "film"),
        ("huashu-finance-chart", 7, "film"),
        ("huashu-art-showreel", 14.358125, "showcase"),
    ):
        base = CASES / cid
        demo = base / "demo"
        html_path = demo / "index.html"
        html = html_path.read_text(encoding="utf-8")
        html = re.sub(r'(?m)^\s*@font-face\s*\{[^}]*\}\s*$', '', html)
        html = re.sub(r'<style id="om-fonts">.*?</style>\s*', '', html, flags=re.S)
        html = html.replace('src="vendor/', 'src="../../../shared/')
        html = html.replace('src="../../shared/', 'src="../../../shared/')
        html = re.sub(r"window\.FONT_FACES\s*=\s*\[.*?\]\.map\([^;]+;", "window.FONT_FACES = [];", html, flags=re.S)
        html = html.replace('"Noto Sans SC"', '"Noto Sans SC", "PingFang SC", "Microsoft YaHei"')
        html = html.replace('"Inter"', '"Inter", "PingFang SC", "Microsoft YaHei"')
        html = html.replace('"Poppins"', '"Poppins", "PingFang SC", "Microsoft YaHei"')
        html_path.write_text(html, encoding="utf-8")
        for sub in ("vendor", "assets"):
            p = demo / sub
            if p.exists():
                shutil.rmtree(p)
        meta_path = base / "style.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta["licenseNote"] = HUASHU_NOTE
        meta.setdefault("grammar", {
            "informationShape": "口播与词级花字" if cid.endswith("talking-head") else (
                "财经数据与单一标注" if cid.endswith("finance-chart") else "艺术史快切与画风蒙太奇"),
            "visualSyntax": "人像避让 + 名牌/数字卡/花字分层" if cid.endswith("talking-head") else (
                "经济学人式坐标系 + 留白 + 红涨绿跌" if cid.endswith("finance-chart") else "15 个时代画风连续变奏"),
            "motionSyntax": "词级 cues 触发包装" if cid.endswith("talking-head") else (
                "版式先出 → 坐标 → 数据长出 → 单点标注" if cid.endswith("finance-chart") else "按音乐八分音符精准快切"),
            "useWhen": "真人口播需要包装信息" if cid.endswith("talking-head") else (
                "可核验财务数字与趋势叙事" if cid.endswith("finance-chart") else "需要高密度展示多种视觉风格"),
            "avoidWhen": "无口播的纯动效" if cid.endswith("talking-head") else (
                "没有数据支撑的观点" if cid.endswith("finance-chart") else "需要长时间停留在单一画风"),
            "antiPatterns": "花字遮挡人脸或全片堆满特效" if cid.endswith("talking-head") else (
                "同时标注多个结论" if cid.endswith("finance-chart") else "只抄时代配色却丢失各自笔触与构图"),
            "minimalMechanism": "词级 #om-cues + GSAP paused timeline" if cid.endswith("talking-head") else (
                "CLIP.mount + #clip-spec 裸 JSON 数组" if cid.endswith("finance-chart") else "art-motion engine + 128 BPM 八分音符时钟"),
        })
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("slimmed", cid)


def main() -> None:
    copy_shared()
    import_templates()
    slim_existing()


if __name__ == "__main__":
    main()
