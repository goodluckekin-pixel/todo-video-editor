"""Build the native authoring supplement beside the two existing backend indexes.
Run against a fresh output directory; never modify the upstream checkouts.
"""
import argparse
import json
import re
from pathlib import Path


def build(library, lemo, huashu, explainer, output, styles_only=False):
    def put(dest, src):
        target = output / dest
        raw = src.read_bytes()
        if target.exists() and target.read_bytes() == raw:
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as f:
            f.write(raw)

    if output.exists() and not styles_only:
        raise ValueError("Use an empty, new output path")
    output.mkdir(parents=True, exist_ok=True)
    for root, name, skill, guides in [
        (explainer, "explainer-video", "skills/explainer-video",
         ["AGENTS.md", "LICENSE", "styles/INDEX.md"]),
        (huashu, "huashu-motion", "skills/huashu-motion", ["LICENSE", "THIRD_PARTY.md"]),
        (lemo, "lemo-opuscar", "plugin/skills/lemo-opuscar",
         ["AGENTS.md", "DIRECTOR.md", "TECHNIQUE.md", "LICENSE", "MY-STYLES.md", "core/lib.js", "core/three/post.js"]),
    ]:
        base = Path(name) / "common"
        put(base / "SKILL.md", root / skill / "SKILL.md")
        for g in guides:
            put(base / g, root / g)
        for f in (root / skill / "references").rglob("*.md"):
            rel = f.relative_to(root / skill)
            if "scores" not in rel.parts and f.name not in ("music.md", "music-sources.md", "audio-tts-guide.md"):
                put(base / rel, f)

    counts = {}
    for folder in ("visual-cases", "style-grammars"):
        cards = json.loads((library / folder / "INDEX.json").read_text("utf8"))["cases"]
        for card in cards:
            cid = card["id"]
            if not re.fullmatch("[a-z0-9_-]+", cid) or cid in counts:
                raise ValueError(cid)
            if folder == "style-grammars":
                engine = "lemo-opuscar"
                slug = card["slug"]
                if cid != "lemo-" + slug:
                    raise ValueError(cid)
                style = lemo / "styles" / slug
                if (style / "STYLE.md").read_text("utf8").strip() != (library / card["stylePath"]).read_text("utf8").strip():
                    raise ValueError("Refresh STYLE.md for " + cid)
                # Direct source style prompt, never a locally rewritten summary.
                put(Path(engine) / "cases" / cid / "STYLE.md", style / "STYLE.md")
                base = Path(engine) / "cases" / cid / "technique"
                put(base / "DEMO.md", style / "DEMO.md")
                demo = style / "demo"
                # Read-only visual source for technique study after treatment. No media, scores or builds.
                for f in demo.rglob("*"):
                    rel = f.relative_to(demo)
                    if any(x in rel.parts for x in ["audio", "music", "voices", "voice", "tools", "vendor", "node_modules"]):
                        continue
                    if f.name in ("CREDITS", "index.html") or (f.suffix == ".js" and not re.search(
                            r"score|sound|music|audio|synth|song|sfx|\.min\.js", f.name, re.I)):
                        put(base / (rel.as_posix() + ".txt"), f)
            elif cid.startswith("huashu-"):
                engine = "huashu-motion"
                base = Path(engine) / "cases" / cid
                if cid == "huashu-art-showreel":
                    src = huashu / "examples/showcase/assets/fonts"
                    fonts = sorted(p.name for p in src.glob("*.woff"))
                    for font in fonts:
                        put(Path(engine) / "fonts" / font, src / font)
                    for name in ["LICENSES.md", "OFL.txt"]:
                        put(base / name, src / name)
                    (output / base / "fonts.json").write_text(json.dumps(fonts), encoding="utf8")
                else:
                    src = huashu / "templates" / cid.removeprefix("huashu-")
                    for f in ["index.html", "template.json"]:
                        put(base / f, src / f)
                    if cid in ("huashu-ui-space", "huashu-object-3d"):
                        put(base / "materials.md", src / "materials.md")
                        for name in ["studio.jpg", "cursor.svg", "comment.svg"]:
                            if cid == "huashu-object-3d" or name == "studio.jpg":
                                put(base / "assets" / name, huashu / "templates/object-3d/assets" / name)
                    spec = json.loads((src / "template.json").read_text("utf8"))
                    fonts = {Path(p).name for p in spec.get("copy", {}) if p.endswith(".woff")}
                    fonts.update(re.findall(r'assets/fonts/([\w.-]+\.woff)', (src / "index.html").read_text("utf8")))
                    for font in fonts:
                        put(Path(engine) / "fonts" / font, huashu / "fonts" / font)
                    for notice in ("OFL.txt", "LICENSES.md"):
                        put(Path(engine) / "fonts" / notice, huashu / "fonts" / notice)
                    (output / base / "fonts.json").write_text(json.dumps(sorted(fonts)), encoding="utf8")
            else:
                engine = "explainer-video"
                for f in ["demo/index.html", "STYLE.md"]:
                    orig = explainer / "styles" / cid / f
                    adapted = library / "visual-cases/cases" / cid / f
                    if orig.read_text("utf8").strip() != adapted.read_text("utf8").strip():
                        raise ValueError("Refresh scene " + cid)
                put(Path(engine) / "common" / "styles" / cid / "STYLE.md",
                    explainer / "styles" / cid / "STYLE.md")
            counts[cid] = engine
    (output / "routes.json").write_text(json.dumps(counts, sort_keys=True, indent=2), encoding="utf8")
    print({engine: list(counts.values()).count(engine) for engine in sorted(set(counts.values()))})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("library", "lemo", "huashu", "explainer", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--styles-only", action="store_true",
                        help="incrementally fill missing original STYLE.md files in an existing output")
    build(**vars(parser.parse_args()))
