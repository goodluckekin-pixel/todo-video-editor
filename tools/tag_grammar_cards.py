"""Tag design grammar cards with structured scene and delivery labels.

Idempotent: updates both indexes and the per-case style.json files so that
`build_index.py` preserves the labels on rebuild.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "todo-video-editor"
CASE_INDEX = SKILL / "visual-cases" / "INDEX.json"
STYLE_INDEX = SKILL / "style-grammars" / "INDEX.json"

SCENES = {
    "知识讲解/科普教学": [
        (r"科普|教学|讲解|课程|教育|知识|tutorial|explainer|science explainer|how-to|操作指南|新手指引|帮助中心|安装指南|数学|推导|biomedicine|材料科学|护肤科学|儿童学习|science|白板|板书", 3),
    ],
    "口播配套": [
        (r"口播|talking.?head|出镜|主播|词级|花字|名牌|word.level", 5),
    ],
    "产品发布/界面演示": [
        (r"发布会|keynote|launch|onboarding|产品发布|产品演示|界面|UI|SaaS|终端|应用|App|官网|产品页|产品教程|功能|参数讲解|规格讲解|开箱", 3),
    ],
    "数据叙事/图表对比": [
        (r"数据|图表|chart|排行|排名|对比|比较|percent|百分比|财报|统计|K\s?线|柱状|折线|数据可视化|年度报告|选项对比|scoreboard|增长率|份额", 3),
    ],
    "商业拆解/行业分析": [
        (r"商业|财富|金融|经济|成本|账单|价格|融资|投资|市场|行业|供应链|公司|利润|复利|营收|资产|货币|基金|创业|独立开发|商业模式|investor", 3),
    ],
    "纪实调查/新闻剪辑": [
        (r"调查|悬案|新闻|纪实|档案|证据|起底|目击|案卷|报道|vox|investigation|news|archive|事实核查|dossier|证据链|剪报", 3),
    ],
    "时间线/历史演变": [
        (r"时间线|历史|演变|年表|编年|timeline|history|chronicle|世纪|年代|变迁|timelapse|year in review|周年", 3),
    ],
    "机制拆解/原理剖面": [
        (r"原理|机制|拆解|剖面|cutaway|exploded|爆炸图|内部构造|算法|电路|电气|工程|如何工作|架构|流向|能量|电流|管道|工作流", 3),
    ],
    "故事叙事/角色表演": [
        (r"故事|角色|人物|火柴人|绘本|民间|童话|传说|神话|寓言|叙事|表演|puppet|stickman|character|story|folklore|fable|legends|picture book|喜剧|幽默|情感", 3),
    ],
    "Showreel/片头": [
        (r"showreel|片头|开场|title sequence|trailer|预告|快切|蒙太奇|montage|音乐短片|音乐蒙太奇|倒计时|countdown|年度回顾|混剪|活动开场|活动海报|节拍", 3),
    ],
}

DELIVERY = {
    "口播出镜": [(r"口播|talking.?head|出镜|主播|词级|花字|名牌", 5)],
    "字幕静音可读": [(r"静音|sound off|字幕新闻|caption|silent storytelling|静音叙事", 5)],
    "音乐节拍驱动": [(r"showreel|快切|按拍|beat.locked|八分音符|music montage|音乐蒙太奇|countdown|倒计时|kinetic|音乐短片|综艺|节奏", 4)],
    "旁白驱动": [(r"科普|讲解|教学|explainer|narrat|旁白|解说|调查|新闻|商业|历史|数据|行业|教程|guide|报告|档案", 3)],
    "无解说纯画面": [(r"ambient|氛围|视觉随笔|片头|title|无解说|纯画面|实验|艺术|海报|预告", 3)],
}
DELIVERY_ORDER = ["口播出镜", "字幕静音可读", "音乐节拍驱动", "旁白驱动", "无解说纯画面"]

# Explicit corrections for cards whose free text alone is ambiguous.
OVERRIDES = {
    "huashu-talking-head": (["口播配套"], "口播出镜"),
    "huashu-kinetic-type": (["口播配套", "Showreel/片头"], "音乐节拍驱动"),
    "lemo-caption-news": (["纪实调查/新闻剪辑"], "字幕静音可读"),
    "lemo-whiteboard": (["知识讲解/科普教学"], "旁白驱动"),
    "lemo-dataviz": (["数据叙事/图表对比", "知识讲解/科普教学"], "旁白驱动"),
    "lemo-swiss-motion": (["Showreel/片头", "知识讲解/科普教学"], "音乐节拍驱动"),
    "huashu-art-showreel": (["Showreel/片头"], "音乐节拍驱动"),
}


def read(p):
    return p.read_text(encoding="utf-8")


def write(p, obj):
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def score(patterns, blob):
    total = 0
    for pat, weight in patterns:
        total += weight * min(3, len(re.findall(pat, blob, re.I)))
    return total


def tag(entry):
    if entry["id"] in OVERRIDES:
        return OVERRIDES[entry["id"]]
    parts = [
        entry.get("name", ""), entry.get("nameEn", ""), entry.get("description", ""),
        entry.get("descriptionEn", ""), entry.get("station", ""), entry.get("category", ""),
        " ".join(entry.get("videoTypes", [])), " ".join(entry.get("uses", [])),
    ]
    g = entry.get("grammar", {})
    strong = " ".join(str(g.get(k, "")) for k in ("informationShape", "useWhen"))
    blob = (strong + " ") * 3 + " ".join(parts) * 2
    ranked = sorted(((score(pats, blob), name) for name, pats in SCENES.items()),
                    key=lambda x: (-x[0], x[1]))
    picked = [name for s, name in ranked if s >= 6][:3]
    if not picked:
        picked = [ranked[0][1]]
    d_ranked = sorted(((score(pats, blob), name) for name, pats in DELIVERY.items()),
                      key=lambda x: (-x[0], DELIVERY_ORDER.index(x[1])))
    delivery = d_ranked[0][1] if d_ranked[0][0] > 0 else "旁白驱动"
    return picked, delivery


def main():
    case_data = json.loads(read(CASE_INDEX))
    for item in case_data["cases"]:
        scenes, delivery = tag(item)
        item["scenes"] = scenes
        item["delivery"] = delivery
        meta_path = SKILL / item["metaPath"]
        meta = json.loads(read(meta_path))
        meta["scenes"] = scenes
        meta["delivery"] = delivery
        write(meta_path, meta)
    write(CASE_INDEX, case_data)

    style_data = json.loads(read(STYLE_INDEX))
    for item in style_data["cases"]:
        scenes, delivery = tag(item)
        item["scenes"] = scenes
        item["delivery"] = delivery
    write(STYLE_INDEX, style_data)
    print(f"Tagged {len(case_data['cases'])} cases and {len(style_data['cases'])} style grammars")


if __name__ == "__main__":
    main()
