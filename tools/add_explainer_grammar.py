#!/usr/bin/env python3
"""Derive lightweight Design Grammar Cards for explainer-video cases.

Reads each case's style.json and STYLE.md, and adds a 7-field `grammar`
object so search_cases returns design language for every case, not just
the huashu-motion ones. Idempotent: re-running only updates `grammar`
when `--force` is passed, otherwise fills missing ones.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "skills/todo-video-editor/visual-cases/cases"

# 信息形状按「题材/用途优先、技术手段降权」打分选取；避免 3D 把所有案例都归为空间
SHAPES = [
    ("产品 / 界面",
     r"产品|界面|UI|发布会|开箱|应用|App|keynote|bento|官网|独立开发|展示页|旗舰",
     "需要观众看清产品形态、界面细节或功能差异",
     "没有真实界面或产品可展示时硬套截图卡；同一张截图换配色充当多个镜头"),
    ("数据与比较",
     r"图表|chart|数据|排行|增长|对比|百分比|财报|统计|K\s?线|rank|柱状|折线|营收|市值",
     "需要让观众看懂可核验的数字、趋势或差异",
     "一屏塞进多项结论；把未经验证的数字当作事实呈现"),
    ("时间 / 演变",
     r"编年|年表|时间线|timeline|演变|历史|进程|年代|延时|timelapse|版图变迁|外交史|兴衰|发展史",
     "需要展示事件先后、因果积累或长期变化",
     "把并列信息误画成因果；时间跨度与节奏脱节"),
    ("机制 / 拆解",
     r"原理|机制|剖面|拆解|cutaway|爆炸图|exploded|如何工作|工作流|算法|电路|内部|解剖",
     "需要解释一个系统内部如何运作、部件如何配合",
     "只给结论不给过程；图形变化与讲解步骤脱节"),
    ("人物 / 观点",
     r"人物|角色|火柴人|故事|访谈|口播|讲述|心理|自律|觉醒|演讲|character|stickman|puppet",
     "需要借人物意图、反应或讲述建立代入感",
     "人物持续无意义微动；只换标题板却没有人物的动作与视线"),
    ("观点 / 清单",
     r"盘点|清单|理由|步骤|建议|评测|list|ranking|top\s?\d|要点|方法论",
     "需要快速组织多个并列要点或给出清晰结论",
     "每页只换配色沿用同一版式；给每个词都加动画"),
    ("空间 / 系统关系",
     r"三维|3D|globe|地图|空间|建筑|城市|轨道|网络|基础设施|地球|卫星|海底|机械|工程|透视|走廊|金库|调查",
     "需要观众看清各部分在空间中的位置、尺度或连接关系",
     "只继承配色与光点却丢掉观察位置与尺度；镜头旋转快到看不清结构"),
]

STYLE_WORDS = re.compile(
    r"Three\.js|WebGL|GLSL|Canvas|SVG|CSS|2\.5D|3D|flat|vector|ink|parchment|halftone|"
    r"clay|pixel|isometric|noir|cinematic|minimal|doodle|stick|gradient|shader|paper|"
    r"collage|glass|lighting|physical|grain|silhouette|typograph|chalk|watercolor",
    re.I)
MOTION_WORDS = re.compile(
    r"parallax|cameraPath|zoom|pan|turntable|orbit|morph|particle|simulation|"
    r"timeline|race|wave|spline|bezier|transition|sequence|cutaway|track|kinetic|"
    r"spring|bounce|physics|tween",
    re.I)
HEADER_CELL = re.compile(r"^(time|shot|camera|action|frame|镜头|时间|画面|备注|host review)", re.I)


def clean(text: str, limit: int = 150) -> str:
    text = re.sub(r"\s+", " ", text).replace("**", "").strip()
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"^[-*>\s]+", "", text)
    text = text[:limit].rstrip("，,。.；; ") + ("…" if len(text) > limit else "")
    return text


def first_paragraph(md: str) -> str:
    lines = [l.strip() for l in md.splitlines() if l.strip() and not l.startswith("#")]
    for l in lines[:6]:
        if len(l) > 60 and not l.startswith("|") and not l.startswith("-"):
            return clean(l, 180)
    return ""


def section_text(md: str, keywords: tuple[str, ...]) -> str:
    parts = re.split(r"(?m)^##\s+", md)
    for part in parts[1:]:
        head, _, body = part.partition("\n")
        if any(k.lower() in head.lower() for k in keywords):
            return body.strip()
    return ""


def table_column(body: str, column: int = 1) -> list[str]:
    rows = []
    for line in body.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) > column and not re.fullmatch(r"[-:\s]+", cells[column]):
            cell = cells[column]
            if HEADER_CELL.search(cell):
                continue
            rows.append(cell)
    return rows


def pick_shape(meta: dict) -> tuple[str, str, str]:
    subject = " ".join([
        meta.get("stationTitleZh", ""), meta.get("titleZh", ""),
        meta.get("taglineZh", ""), " ".join(meta.get("bestForZh", [])),
    ])
    tech = " ".join(meta.get("tech", []))
    best = ("概念 / 讲解", "需要把一个抽象概念讲清楚并建立直观理解",
            "只堆形容词与装饰动效，没有让观众看见概念之间的关系")
    top = 0
    for label, pattern, use_when, anti in SHAPES:
        hits = len(re.findall(pattern, subject, re.I))
        # Tech words are weak evidence about information shape.
        hits += 0.25 * len(re.findall(pattern, tech, re.I))
        if hits > top:
            top, best = hits, (label, use_when, anti)
    return best


def build_grammar(meta: dict, md: str) -> dict:
    shape, use_when, anti = pick_shape(meta)
    tech = meta.get("tech", [])
    style_terms = list(dict.fromkeys(m.group() for m in STYLE_WORDS.finditer(" ".join(tech))))
    motion_terms = list(dict.fromkeys(m.group() for m in MOTION_WORDS.finditer(" ".join(tech))))

    art = section_text(md, ("art direction", "visual direction", "visual dna", "direction", "composition", "color & material"))
    shot = section_text(md, ("shot plan", "shot list", "cut sheet", "choreography", "production notes"))
    anti_sec = section_text(md, ("anti-pattern", "forbidden", "strict prohibition"))
    adapt = section_text(md, ("adapting", "framing", "playback", "implementation"))

    visual = []
    if style_terms:
        visual.append(" / ".join(style_terms[:6]))
    if meta.get("palette"):
        visual.append("色板 " + " ".join(meta["palette"][:5]))
    if art:
        first = clean(first_paragraph(art) or art, 120)
        if first:
            visual.append(first)
    visual_syntax = "；".join(v for v in visual if v)[:240] or shape

    motion = []
    actions = table_column(shot, 1) if shot else []
    for row in actions[:3]:
        if re.search(r"[A-Za-z]{4,}|[\u4e00-\u9fff]{4,}", row):
            motion.append(clean(row, 70))
    if not motion and motion_terms:
        motion.append(" / ".join(motion_terms[:6]))
    if not motion:
        motion.append(clean(meta.get("taglineZh", ""), 110))
    motion_syntax = " → ".join(motion)[:240]

    use = "；".join(meta.get("bestForZh", [])[:3]) or use_when
    if anti_sec:
        first_rule = next((clean(l, 90) for l in anti_sec.splitlines()
                           if len(l.strip().lstrip("-*0123456789. ")) > 24), "")
        if first_rule:
            anti = anti + "；" + first_rule

    mechanism = [" / ".join(tech[:6])] if tech else []
    if adapt:
        first_line = next((clean(l, 110) for l in adapt.splitlines()
                           if len(l.strip().lstrip("-* ")) > 30), "")
        if first_line:
            mechanism.append(first_line)
    minimal = "；".join(mechanism)[:240] or "按 OpenFilm 原生 frame(t) 确定性驱动"

    return {
        "informationShape": shape,
        "visualSyntax": visual_syntax,
        "motionSyntax": motion_syntax,
        "useWhen": use,
        "avoidWhen": f"不适合只用同一套{shape}语法硬套其他信息形状的内容",
        "antiPatterns": anti,
        "minimalMechanism": minimal,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="recompute explainer grammar even if present")
    args = ap.parse_args()
    n = 0
    for meta_path in sorted(CASES.glob("*/style.json")):
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta.get("source") == "https://github.com/alchaincyf/huashu-motion":
            continue
        if meta.get("grammar") and not args.force:
            continue
        md_path = meta_path.parent / "STYLE.md"
        md = md_path.read_text(encoding="utf-8") if md_path.is_file() else ""
        meta["grammar"] = build_grammar(meta, md)
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        n += 1
    print(f"updated grammar on {n} explainer cases")


if __name__ == "__main__":
    main()
