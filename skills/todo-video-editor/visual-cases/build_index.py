#!/usr/bin/env python3
"""Build visual-cases/INDEX.json from the bundled case sources.

Reproducible: run from any cwd. Reads cases/<slug>/{style.json,STYLE.md,demo/index.html}
and emits a lightweight, unified index so the agent can search without loading
the full case library. Re-run after adding a new case directory.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CASES = ROOT / "cases"
OUT = ROOT / "INDEX.json"

MIT_NOTE = "explainer-video 仓库 MIT License (Copyright 2026 Crazy Mei); 案例源码可商用/修改/分发，须保留 MIT 声明。"

# 归纳哪些实现技术属于"视觉风格"与"动画表现形式"，避免在索引里塞整段说明。
STYLE_HINTS = ("canvas", "svg", "three", "webgl", "shader", "glsl", "css", "2.5d", "3d",
               "vector", "ink", "parchment", "flat", "gradient", "halftone", "clay",
               "pixel", "isometric", "noir", "cinematic", "minimal", "doodle", "stick")
MOTION_HINTS = ("animated", "motion", "physics", "particle", "morph", "timeline", "wave",
                "spline", "bezier", "contour", "race", "parallax", "turntable", "kinetic",
                "sequence", "simulation", "cutaway", "track", "orbit", "transition")


def first_sentences(text: str, limit: int = 3) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    parts = re.split(r"(?<=[.!?。！？])\s+", text)
    return " ".join(parts[:limit]).strip()


def extract_camera(style_md: str) -> str:
    """Pull camera / choreography lines from STYLE.md without loading the whole doc."""
    lines = style_md.splitlines()
    hits = []
    for line in lines:
        low = line.lower()
        if any(k in low for k in ("camera", "shot plan", "choreography", "运镜", "镜头", "zoom", "pan ", "track", "punch in", "pull back", "overhead")):
            clean = line.strip().strip("-*|")
            if clean and len(clean) < 240:
                hits.append(clean)
    return first_sentences(" ".join(hits[:3]), 3)[:400]


def extract_third_party(style_md: str) -> str:
    lines = []
    for line in style_md.splitlines():
        if re.search(r"CC BY|creativecommons|attribution|copyright|\(c\)|©|mapzen|sentinel|nasa", line, re.I):
            clean = line.strip().strip("-* ")
            if clean:
                lines.append(clean[:220])
    return " | ".join(lines[:6])


def demo_dependencies(html: str) -> list[str]:
    deps: list[str] = []
    for m in re.finditer(r'from\s*["\']([^"\']+)["\']', html):
        src = m.group(1)
        if src == "three":
            deps.append("three")
        elif src.startswith("/core/runtime/"):
            deps.append("explainer-runtime:" + src.rsplit("/", 1)[-1])
        elif src.startswith("/node_modules/three/"):
            deps.append("three-addon:" + src.rsplit("/", 1)[-1])
    # stable, ordered, unique
    seen, out = set(), []
    for d in deps:
        if d not in seen:
            seen.add(d)
            out.append(d)
    return out


def openfilm_fit(tech: list[str], deps: list[str], html: str = "") -> str:
    notes = []
    if any("three" in t.lower() for t in tech) or any(d.startswith("three") for d in deps):
        notes.append("含 Three.js/WebGL：frame(t) 内需 preserveDrawingBuffer:true 并在 resolve 前 readPixels 同步")
    if any(d.startswith("explainer-runtime:stage") for d in deps):
        notes.append("可用 prepare-case.mjs 保留原舞台，由 frame(t) 驱动 seekTo(t)")
    if "window.__timelines" in html or "CLIP.mount" in html:
        notes.append("GSAP paused timeline 案例：可由 frame(t) 调用 tl.time(t) 驱动；须排查 history-dependent 补间")
    notes.append("画面仅依赖 t；同一 t 必须同画面；页面无声音，声音由时间轴 clip 承载")
    return "；".join(notes)


def main() -> int:
    entries = []
    for d in sorted(p for p in CASES.iterdir() if p.is_dir()):
        meta_path = d / "style.json"
        style_path = d / "STYLE.md"
        html_path = d / "demo" / "index.html"
        if not (meta_path.is_file() and style_path.is_file() and html_path.is_file()):
            print(f"skip incomplete case: {d.name}", file=sys.stderr)
            continue
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        style_md = style_path.read_text(encoding="utf-8")
        html = html_path.read_text(encoding="utf-8", errors="replace")

        tech = meta.get("tech") or []
        deps = demo_dependencies(html)
        tagline = meta.get("taglineZh") or ""
        title = meta.get("titleZh") or meta.get("id") or d.name
        best_for = meta.get("bestForZh") or []

        entries.append({
            "id": meta.get("id") or d.name,
            "name": title,
            "nameEn": meta.get("titleEn", ""),
            "description": tagline,
            "station": meta.get("stationTitleZh", ""),
            "videoTypes": best_for,
            "visualStyle": ", ".join(t for t in tech if any(h in t.lower() for h in STYLE_HINTS)) or meta.get("stationTitleZh", ""),
            "animation": ", ".join(t for t in tech if any(h in t.lower() for h in MOTION_HINTS)),
            "techniques": tech,
            "camera": extract_camera(style_md),
            "codePath": f"visual-cases/cases/{d.name}/demo/index.html",
            "dependencies": deps,
            "demoPath": f"visual-cases/cases/{d.name}/demo/index.html",
            "openfilmFit": openfilm_fit(tech, deps, html),
            "license": meta.get("licenseNote") or MIT_NOTE,
            "thirdPartyAssets": extract_third_party(style_md),
            "supports": meta.get("supports", []),
            "duration": meta.get("duration"),
            "palette": meta.get("palette", []),
            "benchmark": (meta.get("benchmarkChannel") or {}).get("name", ""),
            "detailPath": f"visual-cases/cases/{d.name}/STYLE.md",
            "metaPath": f"visual-cases/cases/{d.name}/style.json",
        })

    index = {
        "schema": "todo-video-editor.visual-cases/1",
        "source": "https://github.com/doorlessai/explainer-video | https://github.com/alchaincyf/huashu-motion",
        "sourceLicense": "MIT（多来源，逐案例署名见各条 license 字段）",
        "count": len(entries),
        "usage": "先读本轻量索引；命中后按 detailPath / codePath 读取单个案例；禁止一次性加载全部案例。",
        "cases": entries,
    }
    OUT.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {OUT} with {len(entries)} cases ({OUT.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
