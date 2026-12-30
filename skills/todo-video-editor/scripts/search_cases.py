"""Offline retrieval over the cached backend art-direction catalog.

First fetch the full catalog JSON with `python scripts/art_direction.py index`
(requires Todo Studio authorization). This script then reads the local cache
only: no network, no credentials, no bundled example library.
"""
import argparse
from native_engines import ENGINES, engine_for
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX_FILE = Path(os.environ.get("ART_DIRECTION_INDEX",
                                 str(Path.home() / ".openfilm" / "art-direction-index.json")))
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
        "角色 人物": r"角色|人物|火柴人|stickman|character|puppet|speaker|讲述者",
        "图表 数据 信息图": r"图表|chart|candlestick|K\s?线|柱状|折线|数据图|stat.chart",
        "发布会 界面 截图": r"发布会|keynote|界面|截图|ui.space|产品演示",
        "黑板 数学 推导": r"黑板|粉笔|chalk|推导|公式|3b1b|manim",
        "白板 手绘 流程": r"白板|马克笔|whiteboard|手绘|边讲边画",
        "剪报 拼贴 桌面": r"剪报|拼贴|vox|collage desk|桌面",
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
}

SCENE_LABELS = (
    "知识讲解/科普教学", "口播配套", "产品发布/界面演示", "数据叙事/图表对比",
    "商业拆解/行业分析", "纪实调查/新闻剪辑", "时间线/历史演变",
    "机制拆解/原理剖面", "故事叙事/角色表演", "Showreel/片头",
)
SCENE_ALIASES = {
    "口播": "口播配套", "知识讲解": "知识讲解/科普教学", "讲解": "知识讲解/科普教学",
    "科普": "知识讲解/科普教学", "教学": "知识讲解/科普教学",
    "发布会": "产品发布/界面演示", "产品": "产品发布/界面演示", "界面": "产品发布/界面演示",
    "数据": "数据叙事/图表对比", "图表": "数据叙事/图表对比",
    "商业": "商业拆解/行业分析", "财经": "商业拆解/行业分析",
    "调查": "纪实调查/新闻剪辑", "新闻": "纪实调查/新闻剪辑",
    "历史": "时间线/历史演变", "时间线": "时间线/历史演变",
    "机制": "机制拆解/原理剖面", "原理": "机制拆解/原理剖面",
    "故事": "故事叙事/角色表演", "角色": "故事叙事/角色表演",
    "片头": "Showreel/片头", "showreel": "Showreel/片头", "Showreel": "Showreel/片头",
}


def parse_scenes(value):
    if not value:
        return set()
    wanted = set()
    for raw in re.split(r"[,，]+", value.strip()):
        key = raw.strip()
        if not key:
            continue
        matched = next((label for label in SCENE_LABELS if key in label), None)
        wanted.add(matched or SCENE_ALIASES.get(key, key))
    return wanted


def load_catalog():
    """Read the cached backend catalog; return (case_cards, style_cards, mg_cards)."""
    if not INDEX_FILE.is_file():
        raise SystemExit(
            f"未找到示例目录缓存 {INDEX_FILE}；"
            "请先运行 `python scripts/art_direction.py index` 获取授权目录 JSON。"
        )
    try:
        data = json.loads(INDEX_FILE.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise SystemExit(f"示例目录缓存损坏，请重新运行 `python scripts/art_direction.py index`：{exc}")
    cards = data.get("cards", [])
    cases = [c for c in cards if c.get("kind", "case") == "case"]
    styles = [c for c in cards if c.get("kind") == "style-grammar"]
    mg_styles = [c for c in cards if c.get("kind") == "mg-style"]
    return cases, styles, mg_styles


def cues_for(card, facet):
    text = " ".join(str(card.get(k, "")) for k in ("name", "nameEn", "category", "delivery"))
    text += " " + " ".join(card.get("uses") or []) + " " + " ".join(card.get("scenes") or [])
    out = {}
    for kind, rules in RULES.items():
        if facet not in ("all", kind):
            continue
        for tag, pattern in rules.items():
            match = re.search(pattern, text, re.I)
            if match:
                out[tag] = match.group().strip()
    return out


def search(query, facet="all", limit=5, scene=None, engine=None):
    wanted = parse_scenes(scene)
    terms = {t.lower() for t in re.split(r"[\s，,、]+", query.strip()) if t}
    genres = set(re.findall("科普|教程|教学|纪录片|广告|宣传片|剧情|访谈|测评|解说", query))
    terms -= genres
    topics = re.sub(r"做一个|介绍一下|一条|如何|跨越|到达|另一个国家|一分钟以内", " ", query)
    for genre in genres:
        topics = topics.replace(genre, " ")
    phrases = set()
    for word in re.findall(r"[一-鿿]{2,}", topics):
        for n in (2, 3, 4):
            phrases.update(word[i:i+n] for i in range(len(word)-n+1))
    phrases -= set("做一 一个 一条 关于 视频 科普 动画 分钟 如何 到达 什么 为什么 介绍 制作 生成 以内 画面 风格".split())
    phrases = {p for p in phrases if not (set(p) & set("的了吗呢吧啊"))}
    for pattern, related in (
        (r"跨洋|跨越大洋|跨海|海底光缆|海底电缆", "海缆 光缆 跨洋"),
        (r"微信|消息传输|信息传输", "通信 信号"),
        (r"二分查找|折半查找|二分搜索", "算法 搜索"),
        (r"纸飞机", "飞行"),
    ):
        if re.search(pattern, query):
            phrases.update(related.split())

    if (facet == "style" and not engine) or engine == "lemo-opuscar" or (not engine and query.startswith("lemo-")):
        if engine and engine != "lemo-opuscar":
            return []
        return search_styles(query, terms, phrases, limit, wanted=wanted)

    found = []
    for card in load_catalog()[0] + load_catalog()[2]:
        cid = card.get("cardId", "")
        if engine and engine_for(cid) != engine:
            continue
        cues = cues_for(card, facet)
        score = 0
        matches = {}
        for t in sorted(terms):
            matching = {k: v for k, v in cues.items() if t in (k + " " + v).lower()}
            matches.update(matching)
            if t == cid:
                score += 100
            elif matching:
                score += 5
            elif facet == "all" and t in (cid + " " + card.get("name", "") + " " + card.get("nameEn", "")).lower():
                score += 2
        title = card.get("name", "") + " " + card.get("nameEn", "")
        uses = " ".join(card.get("uses") or [])
        extra = " ".join((card.get("nameEn", ""), card.get("category", ""),
                          uses)).lower()
        if facet == "all":
            tags = sorted(g for g in genres if g in title or g in uses or g in card.get("category", ""))
            if tags:
                matches["用途标签"] = " ".join(tags)
                score += 1 + int(any(g in card.get("name", "") for g in tags))
            hits = {t for t in terms if t in extra or t in card.get("category", "")}
            clues = []
            for phrase in sorted(phrases, key=lambda x: (-len(x), x)):
                if phrase in title or phrase in uses:
                    if not any(phrase in longer for longer in clues):
                        clues.append(phrase)
            if hits or clues:
                matches["题材线索"] = " ".join(dict.fromkeys(sorted(hits) + clues[:5]))
                score += min(24, 4*len(hits) + sum(len(c) + (c in title) for c in clues))
            if wanted:
                tagged = set(card.get("scenes", [])) & wanted
                if not tagged:
                    continue
                matches["场景标签"] = " ".join(sorted(tagged))
                score += 20
        if cid == "huashu-math-3b1b" and facet == "all" and re.search("3b1b|3blue1brown|数学推导|黑板推导", query, re.I):
            score += 40
            matches["指定风格"] = "数学推导"
        if not score:
            continue
        entry = {
            "id": cid, "kind": card.get("kind", "case"), "name": card.get("name", ""),
            "clues": matches, "scenes": card.get("scenes", []),
            "delivery": card.get("delivery", ""),
            "engine": card.get("source") or engine_for(cid),
            "sourcePath": card.get("sourcePath", ""),
            "artDirection": "python scripts/art_direction.py prepare " + cid + " --project <project> --aspect <aspect>",
        }
        found.append((score, len(matches), entry))
    ranked = sorted(found, key=lambda v: v[:2], reverse=True)[:limit]
    if not engine and facet == "all" and len(ranked) < limit:
        more = search_styles(query, terms, phrases, limit - len(ranked), wanted=wanted)
        ranked += [(0, 0, e) for e in more]
    return [search_result(v[-1]) for v in ranked]


RESULT_FIELDS = ("id", "kind", "name", "nameEn", "category", "engine", "sourcePath",
                 "scenes", "delivery", "artDirection")


def search_result(entry):
    """Return identity, match categories and source location; never rewritten style descriptions."""
    result = {k: entry[k] for k in RESULT_FIELDS if k in entry}
    result["matched"] = sorted(entry.get("clues", {}).keys())
    return result


def search_styles(query, terms, phrases, limit=5, scale=1.0, wanted=None):
    """Retrieve style grammar cards from the cached backend catalog."""
    found = []
    for item in load_catalog()[1]:
        g = {}
        title = f"{item.get('cardId','')} {item.get('name','')} {item.get('nameEn','')} {item.get('category','')}".lower()
        haystack = " ".join([
            title, " ".join(item.get("uses") or []), " ".join(item.get("scenes") or []),
            item.get("sourcePath", ""), *g.values(),
        ]).lower()
        score = 0
        matches = {}
        for t in sorted(terms):
            if t == item["cardId"]:
                score += 100
                matches["指定风格"] = t
            elif t in title:
                score += 9
                matches["风格精准命中"] = matches.get("风格精准命中", 0) + 1
            elif t in haystack:
                score += 3
                matches["命中"] = t
        for phrase in sorted(phrases, key=lambda x: -len(x)):
            if phrase in haystack and not any(phrase in c for c in matches.get("风格线索", [])):
                matches.setdefault("风格线索", []).append(phrase)
                score += min(12, len(phrase) * 2)
        if matches.get("风格线索"):
            matches["风格线索"] = " ".join(matches["风格线索"][:5])
        if wanted:
            tagged = set(item.get("scenes", [])) & wanted
            if not tagged:
                continue
            matches["场景标签"] = " ".join(sorted(tagged))
            score += 20
        if score >= 6:
            entry = {
                "id": item["cardId"], "kind": "style-grammar", "name": item.get("name", ""),
                "nameEn": item.get("nameEn", ""), "category": item.get("category", ""),
                "clues": matches, "scenes": item.get("scenes", []),
                "delivery": item.get("delivery", ""),
                "engine": item.get("source") or "lemo-opuscar",
                "sourcePath": item.get("sourcePath", ""),
                "artDirection": "python scripts/art_direction.py prepare " + item["cardId"] + " --project <project> --aspect <aspect>",
            }
            found.append((score * scale, len(matches), entry))
    return [search_result(v[-1]) for v in sorted(found, key=lambda v: v[:2], reverse=True)[:limit]]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("terms", nargs="*")
    parser.add_argument("--facet", choices=("all", "style", *RULES), default="all")
    parser.add_argument("--engine", choices=ENGINES, help="仅在指定来源中选型")
    parser.add_argument("--scene", help="按使用场景筛选，可逗号分隔多个，如 口播,知识讲解")
    parser.add_argument("--limit", type=int, choices=range(1, 6), default=5)
    args = parser.parse_args()
    if args.terms or args.scene:
        result = search(" ".join(args.terms), args.facet, args.limit, args.scene, args.engine)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        parser.error("provide keywords or --scene")
