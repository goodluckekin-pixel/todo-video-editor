"""Offline, evidence-based retrieval of local animation references."""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VISUAL = ROOT / "visual-cases"
FACETS = VISUAL / "facets.json"
# Keywords give candidates, not assertions about production quality.
RULES = {
    "art": {
        "绘本 插画 手绘": r"illustrat|绘本|插画|手绘|涂鸦|doodle|sketch",
        "剪纸 拼贴 纸张": r"paper|cutout|collage|拼贴|纸[张面艺]|剪纸",
        "扁平 矢量": r"flat\b|vector|扁平|矢量",
        "微缩 模型": r"diorama|maquette|微缩|miniature",
        "光影 材质": r"shader|物理材质|3D 光影|lighting|physical world|PBR",
        "玻璃 透明": r"玻璃|glass|refraction",
        "排版 动态文字": r"排版|typograph|kinetic type|字效|花字|名牌|口播|talking.?head",
        "古代 历史 地图": r"古代|历史|地图|chronicle|mapboard|parchment",
        "极简 留白": r"极简|minimal|negative space",
        "角色 人物": r"角色|人物|火柴人|stickman|character|puppet",
        "图表 数据 信息图": r"图表|chart|candlestick|K\s?线|柱状|折线|数据图|stat.chart",
    },
    "expression": {
        "比较 对比 反差": r"比较|对照|对比|双线|before.after|split.screen|\bvs\b",
        "距离 尺度 空间缩放": r"尺度|距离|缩放|scale journey|scale comparison|zoom",
        "时间流逝 演变": r"年份|延时|年表|编年史|timeline|timelapse|演变",
        "数量变化 增长 排名": r"数量|增长|排名|复利|排行|growth|ranking|chart race",
        "因果 连锁 传递": r"连锁|传递|多米诺|chain reaction|domino|传播",
        "拆解 局部 整体": r"拆解|剖面|拆分|爆炸图|cutaway|exploded",
        "算法 数学 几何": r"算法|几何|数学|manim|algorithm",
        "循环 递归": r"循环|递归|recursive|feedback loop",
        "追逐 轨迹 路线": r"追逐|轨迹|路线|追踪|trajectory|route",
        "口播 逐字 词级": r"口播|talking.?head|逐字|词级|word.level|花字|名牌",
        "展示 快切 画风": r"showreel|快切|蒙太奇|montage|串烧|画风|艺术史",
    },
    "tech": {
        "眨眼 眼神 表情": r"\b(blink|glance|gaze|eyelid|pupil)\w*\b",
        "肩膀 手臂 伸手 肘 关节": r"\b(shoulder|elbow|wrist|armIK|twoBone|forearm)\w*\b",
        "步态 行走 跑步 奔跑 支撑脚": r"\b(footfall|footstep|gait|walkCycle|runCycle|footIK|walk|runPose|runningPose)\s*\(",
        "膝盖 腿部": r"\b(knee|ankle|thigh)\w*\b",
        "惯性 弹性 回弹": r"\b(spring|bounce|damp|overshoot)\w*\s*\(",
        "碰撞 重力": r"\b(collision|gravity|restitution|collide)\w*\b",
        "披风 布料 次级运动": r"\b(cape|cloth|fabric|drape|scarf)\w*\b",
        "镜头 运镜 视差": r"\b(parallax|cameraPath|cameraMove|lookAt|flyThrough)\w*\b",
        "粒子 烟雾": r"\b(particle|smoke|dust)\w*\b",
        "着色器 Shader": r"ShaderMaterial|fragmentShader|gl_FragColor",
    },
}


def build():
    result = []
    for item in json.loads((VISUAL / "INDEX.json").read_text(encoding="utf-8"))["cases"]:
        text = " ".join(str(item.get(k, "")) for k in
                        ("id", "name", "description", "visualStyle", "techniques", "camera", "animation"))
        code = (ROOT / item["codePath"]).read_text(encoding="utf-8")
        row = {"id": item["id"], "name": item["name"], "description": item["description"]}
        # Retain line numbers but don't match English words in comment lines.
        code = re.sub(r"(?m)^\s*//[^\n]*", lambda m: "\n"*m.group().count("\n"), code)
        for kind, rules in RULES.items():
            hits = {}
            for tag, pattern in rules.items():
                evidence = re.search(pattern, code if kind == "tech" else text, re.I)
                if not evidence:
                    continue
                cue = evidence.group().strip()
                if kind == "tech":
                    cue += " L" + str(code.count("\n", 0, evidence.start()) + 1)
                hits[tag] = cue
            row[kind] = hits
        result.append(row)
    FACETS.write_text(json.dumps(result, ensure_ascii=False, indent=1)+"\n", encoding="utf-8")


def search(query, facet="all", limit=3):
    terms = {t.lower() for t in re.split(r"[\s，,、]+", query.strip()) if t}
    # Match unsegmented Chinese phrases against short catalogue fields.
    genres = set()
    catalogue = {}
    phrases = set()
    if facet == "all":
        items = json.loads((VISUAL / "INDEX.json").read_text(encoding="utf-8"))["cases"]
        catalogue = {item["id"]: item for item in items}
        genres = set(re.findall("科普|教程|教学|纪录片|广告|宣传片|剧情|访谈|测评|解说", query))
        terms -= genres
        topics = re.sub(r"做一个|介绍一下|一条|如何|跨越|到达|另一个国家|一分钟以内", " ", query)
        for genre in genres:
            topics = topics.replace(genre, " ")
        for word in re.findall(r"[一-鿿]{2,}", topics):
            for n in (2, 3, 4):
                phrases.update(word[i:i+n] for i in range(len(word)-n+1))
        phrases -= set("做一 一个 一条 关于 视频 科普 动画 分钟 如何 到达 什么 为什么 介绍 制作 生成 以内 画面 风格".split())
        # Phrases crossing particle characters are noise, e.g. "的视" from "的视频".
        phrases = {p for p in phrases if not (set(p) & set("的了吗呢吧啊"))}
        # Expand concepts, never pin an example ID or imply a technical match.
        for pattern, related in (
            (r"跨洋|跨越大洋|跨海|海底光缆|海底电缆", "海缆 光缆 跨洋"),
            (r"微信|消息传输|信息传输", "通信 信号"),
            (r"二分查找|折半查找|二分搜索", "算法 搜索"),
            (r"纸飞机", "飞行"),
        ):
            if re.search(pattern, query):
                phrases.update(related.split())
    found = []
    for row in json.loads(FACETS.read_text(encoding="utf-8")):
        name = row["id"]
        cues = {k: v for kind in RULES if facet in ("all", kind) for k, v in row[kind].items()}
        score = 0
        matches = {}
        for t in sorted(terms):
            matching = {k: v for k, v in cues.items() if t in (k+" "+v).lower()}
            matches.update(matching)
            if t == name:
                score += 100
            elif matching:
                score += 5
            elif facet == "all" and t in (name+" "+row["description"]+row["name"]).lower():
                score += 2
        if facet == "all":
            item = catalogue[name]
            title = row["name"]+" "+row["description"]
            uses = " ".join(item.get("videoTypes", []))
            extra = " ".join((item.get("nameEn", ""), item.get("visualStyle", ""),
                              item.get("animation", ""), uses)).lower()
            # Genre is weak evidence: a specific scene should outrank a category alone.
            category = item.get("station", "")
            tags = sorted(g for g in genres if g in title or g in uses or g in category)
            if tags:
                matches["用途标签"] = " ".join(tags)
                score += 1 + int(any(g in row["name"] for g in tags))
            hits = {t for t in terms if t in extra or t in category}
            # Prefer longer matches and avoid counting nested fragments twice.
            clues = []
            for phrase in sorted(phrases, key=lambda x: (-len(x), x)):
                if phrase in title or phrase in uses:
                    if not any(phrase in longer for longer in clues):
                        clues.append(phrase)
            if hits or clues:
                matches["题材线索"] = " ".join(dict.fromkeys(sorted(hits)+clues[:5]))
                score += min(24, 4*len(hits)+sum(len(c)+(c in title) for c in clues))
        # Source-audited entry points take priority over keyword clues.
        for cid, keywords, cue in (
            ("fern-3d-crime-room", "步态 行走 跑步 奔跑 支撑脚 膝盖", "walk: 行走支撑与摆动腿，非完整跑步"),
            ("rise-fall-map-essay", "肩膀 肘 手臂 伸手 关节 点头", "arm / offer: 肩肘分段与点头"),
            ("nation-animated-chronicle", "眨眼 眼神 表情 反应", "puppet: 眼神与身体反应"),
        ):
            if name == cid and facet in ("tech", "all") and terms.intersection(keywords.split()):
                matches["已核入口"] = cue
                score += 12
        if not score:
            continue
        folder = VISUAL / "previews"
        info = folder / (name+".json")
        meta = json.loads(info.read_text(encoding="utf-8")) if info.exists() else {}
        base = VISUAL / "cases" / name
        entry = {"id": name, "name": row["name"], "description": row["description"], "clues": matches,
                 "style": str(base/"STYLE.md"), "code": str(base/"demo/index.html")}
        for key, ext in (("cover", ".webp"), ("sheet", ".sheet.webp")):
            path = folder / (name+ext)
            if path.is_file() and (meta.get("cover") if key == "cover" else meta.get("status") == "sampled"):
                entry[key] = str(path)
        if "sheet" in entry:
            entry["seconds"] = meta["frames"]
        found.append((score, "sheet" in entry, len(matches), entry))
    return [v[-1] for v in sorted(found, key=lambda v: v[:3], reverse=True)[:limit]]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("terms", nargs="*")
    parser.add_argument("--facet", choices=("all", *RULES), default="all")
    parser.add_argument("--limit", type=int, choices=range(1,10), default=3)
    parser.add_argument("--build", action="store_true", help="maintainer: regenerate facets.json")
    args = parser.parse_args()
    if args.build:
        build()
    if args.terms:
        print(json.dumps(search(" ".join(args.terms), args.facet, args.limit), ensure_ascii=False, indent=2))
    elif not args.build:
        parser.error("provide a case id or keywords")

