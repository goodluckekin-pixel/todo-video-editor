"""Import lemo-opuscar style prompts as a design-grammar extension library.

Only MIT-licensed style prompts and metadata are imported. Demo films, stills,
posters, fonts, music samples and the three restricted TTS tracks are excluded.
"""
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "todo-video-editor"
DEST = SKILL / "style-grammars"
DEFAULT_SRC = Path(r"C:/Users/李以健/Downloads/lemo-opuscar-main/lemo-opuscar-main")

SENSITIVE = re.compile(
    r"CC BY|creativecommons|attribution|copyright|\(c\)|©|mapzen|sentinel|nasa", re.I
)
REQUIRED = (
    "informationShape", "visualSyntax", "motionSyntax", "useWhen",
    "avoidWhen", "antiPatterns", "minimalMechanism",
)
USES_CN = {
    "Brand identity": "品牌识别", "Events": "活动", "Design education": "设计教学",
    "Social news": "社交新闻", "Report explainers": "报道解释", "Data shorts": "数据短视频",
    "News round-ups": "新闻汇总", "Bulletins": "简报", "Market updates": "市场快讯",
    "Reconstructions": "事件还原", "Fact-checks": "事实核查", "Incident reports": "事件报告",
    "Industry histories": "行业史", "Milestones": "里程碑", "Collective effort": "群体协作",
    "Explainers": "科普讲解", "Online courses": "在线课程", "Science": "科学",
    "Product launches": "产品发布", "SaaS": "SaaS 介绍", "Keynotes": "发布会",
    "Documentaries": "纪录片", "Essays": "影像随笔", "Timeline": "时间线",
    "Children": "儿童内容", "Storytelling": "故事叙事", "Folklore": "民间传说",
    "Culture": "文化", "History": "历史", "Travel": "旅行", "Education": "教育",
    "Technology": "科技", "Gaming": "游戏", "Reviews": "评测", "Lists": "清单",
    "Wuxia": "武侠", "Cultural brands": "文化品牌", "Poetry": "诗歌",
    "Data journalism": "数据新闻", "Reports": "报告", "Climate & science": "气候与科学",
    "Product": "产品", "Product film": "产品片", "Architecture": "建筑",
    "Food": "美食", "Nature": "自然", "Sports": "体育", "Music": "音乐",
    "Fashion": "时尚", "Editorial": "杂志编辑", "Personal": "个人叙事",
    "Openers": "片头", "Titles": "片头字幕", "Explainer": "讲解", "Tutorial": "教程",
    "Infographics": "信息图", "Presentations": "演示", "Pitch": "提案",
    "Documentary": "纪录片", "News": "新闻", "Archive": "档案", "Science": "科学",
    "Interviews": "访谈", "Case studies": "案例研究", "Brand films": "品牌片",
    "Social": "社媒短视频", "Ads": "广告", "Campaigns": "营销活动",
    # Full mapping of remaining lemo-opuscar uses phrases.
    "Game trailers": "游戏预告", "Social shorts": "社媒短视频", "Heritage": "文化遗产",
    "Tech brands": "科技品牌", "Engineering": "工程", "Hardware launches": "硬件发布",
    "Music videos": "音乐短片", "Nostalgia": "怀旧", "Annual reports": "年度报告",
    "Science explainers": "科学讲解", "Story films": "故事短片", "Onboarding": "新手指引",
    "Festivals": "节庆", "Folk tales": "民间故事", "Event openers": "活动开场",
    "Comedy": "喜剧", "Brand history": "品牌历史", "Archive stories": "档案故事",
    "Museums": "博物馆", "Luxury & hospitality": "奢华与酒店", "Galas": "晚会",
    "Invitations": "邀请函", "Developer tools": "开发者工具", "Sci-fi": "科幻",
    "Horror": "惊悚", "Mystery & ARG": "悬疑与互动解谜", "Game teasers": "游戏预热",
    "Tech explainers": "科技讲解", "Toys & kids": "玩具与儿童", "Product builds": "产品制造",
    "Space": "太空", "Option comparisons": "选项对比", "Briefings": "简报",
    "City films": "城市影像", "Music montages": "音乐蒙太奇", "Launches": "发布",
    "Countdowns": "倒计时", "Live events": "现场活动", "Picture books": "绘本",
    "Bedtime stories": "睡前故事", "Kids' learning": "儿童学习", "Investor decks": "融资路演",
    "Energy data": "能源数据", "Museum labels": "博物馆展签", "Brand heritage": "品牌传承",
    "Tech timelines": "科技时间线", "Year in review": "年度回顾", "Variety shows": "综艺",
    "Consumer tech": "消费电子", "Beauty": "美妆", "Humour": "幽默", "Pet content": "宠物内容",
    "Fantasy": "奇幻", "Spec walkthroughs": "参数讲解", "Launch videos": "发布视频",
    "Trade shows": "展会", "Art & culture": "艺术与文化", "Emotional ads": "情感广告",
    "Process explainers": "流程讲解", "Supply chains": "供应链", "Environment": "环境",
    "Site surveys": "实地勘测", "Product tutorials": "产品教程", "Feature launches": "功能发布",
    "World building": "世界观构建", "Calm content": "治愈内容", "Biomedicine": "生物医学",
    "Materials science": "材料科学", "Skincare science": "护肤科学", "Set-up guides": "安装指南",
    "Help centres": "帮助中心", "How-to": "操作指南", "History stories": "历史故事",
    "Fads & eras": "时代风潮", "Anniversaries": "纪念", "Brand stories": "品牌故事",
    "Life milestones": "人生节点", "Minimal ads": "极简广告", "Gift brands": "礼品品牌",
    "Cultural stories": "文化故事", "Children's books": "童书", "Lunar New Year": "春节",
    "Festive greetings": "节庆祝福", "Sports events": "体育赛事", "Visual identity": "视觉识别",
    "Recaps": "回顾盘点", "Indie brands": "独立品牌", "Zines": "独立志",
    "Lifestyle": "生活方式", "Food & drink": "餐饮", "Retro ads": "复古广告",
    "Kids": "儿童", "Climate": "气候", "News explainers": "新闻解读",
    "Geography": "地理", "Myths & folklore": "神话与民俗", "Retro brands": "复古品牌",
    "Silent storytelling": "静音叙事", "Destination guides": "目的地指南",
    "Tourism": "旅游", "Event posters": "活动海报", "Title sequences": "片头字幕",
    "Trailers": "预告片", "Legends": "传说", "Holiday stories": "节日故事",
    "Product pages": "产品页", "Spec explainers": "规格讲解", "Sports analysis": "赛事分析",
    "Match recaps": "比赛集锦", "Coaching": "教学指导", "City promos": "城市宣传",
    "Real estate": "房地产", "Transport": "交通", "Japanese culture": "日本文化",
    "City & travel": "城市与旅行", "Lifestyle brands": "生活方式品牌",
    "Nature documentary": "自然纪录片", "Urban planning": "城市规划", "Exhibitions": "展览",
    "City data": "城市数据", "Craft brands": "手作品牌", "Book trailers": "书籍预告",
}


def read(p):
    return p.read_text(encoding="utf-8")


def write(p, text):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="\n")


def clean(text, limit=130):
    text = re.sub(r"\s+", " ", text).strip()
    text = text.replace("`", "").replace("**", "")
    if len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"
    return text


def safe_lines(text):
    lines = text if isinstance(text, list) else text.splitlines()
    return [ln for ln in lines if not SENSITIVE.search(ln)]


def bullets(text, limit=3, maxlen=120):
    out = []
    for ln in safe_lines(text):
        ln = ln.strip()
        if ln.startswith(("- ", "* ")):
            item = clean(ln[2:], maxlen)
        elif re.match(r"^\|", ln):
            cells = [c.strip() for c in ln.strip("|").split("|")]
            if len(cells) < 2:
                continue
            if all(set(c) <= set("-: ") for c in cells):
                continue
            item = clean(" / ".join(cells[:2]), maxlen)
        else:
            continue
        if item and not SENSITIVE.search(item) and item not in out:
            out.append(item)
        if len(out) >= limit:
            break
    return out


def section_map(md):
    parts = re.split(r"(?m)^## (\d+)\. (.+)$", md)
    return [(parts[i + 1].strip(), parts[i + 2].strip()) for i in range(1, len(parts), 3)]


def bucket(title):
    t = title.lower()
    if "essence" in t:
        return "essence"
    if "native move" in t:
        return "native"
    if "pitfall" in t:
        return "pitfalls"
    if "variation" in t:
        return "variation"
    if "sound" in t:
        return "sound"
    if any(k in t for k in ("motion", "camera", "edit", "shot & layout", "format", "motion and drawing")):
        return "motion"
    return "visual"


def essence_intro(md):
    for ln in safe_lines(md.splitlines()):
        s = ln.strip()
        if s.startswith("> ") and not s.startswith("> References"):
            return clean(s[2:], 150)
    return ""


def essence_not(md):
    body = ""
    parts = re.split(r"(?m)^## (\d+)\. (.+)$", md)
    for i in range(1, len(parts), 3):
        if "essence" in parts[i + 1].lower():
            body = parts[i + 2]
            break
    for ln in safe_lines(body.splitlines()):
        s = ln.strip().lstrip("- ")
        if re.match(r"^Not\b", s):
            return clean(s, 150)
    return ""


def native_names(text):
    out = []
    for ln in safe_lines(text):
        m = re.match(r"^\s*(?:-\s+|\d+\.\s+)\*\*(.+?)\*\*", ln)
        if m:
            out.append(clean(m.group(1).rstrip(" .—–:-"), 50))
        if len(out) >= 4:
            break
    return out


def uses_cn(uses):
    return [USES_CN.get(u, u) for u in uses]


def grammar_for(meta, md):
    secs = {}
    for title, body in section_map(md):
        secs.setdefault(bucket(title), []).append(body)
    joined = {k: "\n".join(v) for k, v in secs.items()}
    intro = essence_intro(md)
    not_line = essence_not(md)
    visual = bullets(joined.get("visual", ""), 3, 115)
    motion = bullets(joined.get("motion", ""), 3, 115)
    pitfalls = bullets(joined.get("pitfalls", ""), 3, 115)
    moves = native_names(joined.get("native", ""))
    uses = uses_cn(meta.get("uses", []))
    shape = f"{meta['cn']}（{meta['en']}）：{intro}" if intro else f"{meta['cn']}（{meta['en']}）"
    return {
        "informationShape": clean(shape, 190),
        "visualSyntax": "；".join(visual) if visual else clean(intro, 160),
        "motionSyntax": "；".join(motion) if motion else clean(intro, 160),
        "useWhen": "、".join(uses) if uses else meta.get("category_cn", ""),
        "avoidWhen": not_line or f"不适用于与{meta['cn']}相反的表达意图",
        "antiPatterns": "；".join(pitfalls) if pitfalls else "避免脱离本风格的材质与运动约束",
        "minimalMechanism": "；".join(moves) if moves else "；".join(bullets(joined.get("native", ""), 3, 90)),
    }


def main():
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_SRC
    if not (src / "styles").is_dir():
        raise SystemExit(f"Source styles/ not found: {src}")
    (DEST / "styles").mkdir(parents=True, exist_ok=True)
    cases = []
    for p in sorted((src / "styles").glob("*/style.json")):
        slug = p.parent.name
        if slug == "_template":
            continue
        meta = json.loads(read(p))
        style_md = read(p.parent / "STYLE.md")
        g = grammar_for(meta, style_md)
        missing = [k for k in REQUIRED if not g.get(k)]
        if missing:
            raise ValueError(f"{slug}: empty grammar fields {missing}")
        write(DEST / "styles" / f"{slug}.md", style_md)
        cases.append({
            "id": f"lemo-{slug}",
            "slug": slug,
            "name": meta["cn"],
            "nameEn": meta["en"],
            "category": meta["category_cn"],
            "categoryEn": meta["category_en"],
            "description": meta["line_cn"],
            "descriptionEn": meta["line"],
            "uses": uses_cn(meta.get("uses", [])),
            "usesRaw": meta.get("uses", []),
            "stylePath": f"style-grammars/styles/{slug}.md",
            "license": "lemo-opuscar 0.1.0 (MIT, Copyright 2026 LemoLab)；仅导入风格提示词与元数据，不含样片视频、静帧、字体、音乐采样与受限配音。",
            "grammar": g,
        })
    index = {
        "schema": "todo-video-editor.style-grammars/1",
        "source": "https://github.com/LemoLab/lemo-opuscar",
        "sourceLicense": "MIT (Copyright 2026 LemoLab)",
        "count": len(cases),
        "usage": "先读本轻量索引中的 grammar 设计语法卡；命中后按需读完整风格提示词，禁止一次性加载全部风格。不复制样片文案、时长与构图，按当前内容自主创作。",
        "cases": cases,
    }
    write(DEST / "INDEX.json", json.dumps(index, ensure_ascii=False, separators=(",", ":")))
    shutil.copyfile(src / "LICENSE", DEST / "LICENSE-lemo-opuscar.txt")
    write(DEST / "README.md", """# 风格设计语法扩展库（lemo-opuscar）

来源于 `LemoLab/lemo-opuscar` 0.1.0（MIT，Copyright 2026 LemoLab）的 59 个风格提示词，按设计语法卡重组，与 `visual-cases/` 的 OpenFilm 关键实现库互补。

- `INDEX.json`：59 个风格的轻量索引，每条含 7 字段 `grammar` 与完整提示词路径。
- `styles/<slug>.md`：完整风格提示词（材料、色彩、字体、运动、镜头、声音、原生动作、反模式、变体空间）。
- `LICENSE-lemo-opuscar.txt`：MIT 许可与署名。

**不导入**样片视频、静帧、海报、第三方字体、音乐采样、配音与 demo 工程；不复制样片文案、时长或构图。完整提示词中的素材来源说明仅作知识背景，实际创作须遵守对应素材许可。
""")
    print(f"Imported {len(cases)} style grammars into {DEST}")


if __name__ == "__main__":
    main()
