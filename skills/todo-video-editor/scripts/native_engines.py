"""Native authoring entry points. OpenFilm owns playback, sound and export."""
import base64
import json
import re
from pathlib import Path

ENGINES = ("huashu-motion", "explainer-video", "lemo-opuscar", "mg-styles-15")


def engine_for(card):
    if card.startswith("huashu-"):
        return "huashu-motion"
    if card.startswith("lemo-"):
        return "lemo-opuscar"
    if card.startswith("mg-"):
        return "mg-styles-15"
    return "explainer-video"


def decode_files(mapping):
    result = {}
    for name, data in mapping.items():
        if not all(re.fullmatch(r"[\w-][\w.-]*", part) and not part.endswith(".")
                   and not re.fullmatch(r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?", part)
                   for part in name.split("/")):
            raise RuntimeError(f"无效依赖路径 {name}")
        result[name] = base64.b64decode(data, validate=True)
    return result


def write_tree(folder, files):
    for name, content in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(content)


def entry(pkg):
    engine = pkg["engine"]
    if engine not in ENGINES:
        raise RuntimeError("未知原生创作引擎")
    docs = decode_files(pkg["native"])
    if not docs.get("SKILL.md") or not docs.get("LICENSE"):
        raise RuntimeError("原生创作包缺少指南或许可")
    if engine == "huashu-motion":
        # Huashu ships a template manifest and source, never a rewritten STYLE.md.
        if "template.json" not in docs and "index.html" not in docs:
            raise RuntimeError("Huashu 原生包缺少 template.json 或 index.html")
    elif "STYLE.md" not in docs:
        card = pkg["spec"]["cardId"]
        original = docs.get(f"styles/{card}/STYLE.md")
        if not original:
            raise RuntimeError("原生创作包缺少原版 STYLE.md")
        docs["STYLE.md"] = original
    if engine == "mg-styles-15" and not docs.get("rubric.md"):
        raise RuntimeError("mg-styles 原生包缺少评审标准")
    return engine, docs


def huashu_scene(html, docs, files):
    """Keep CLIP's actual placeholders, defaults and grammar instead of flattened demo values."""
    for name, data in docs.items():
        if name.startswith("assets/"):
            files[name] = data
    for name in json.loads(docs.get("fonts.json", b"[]")):
        files["assets/fonts/" + name] = docs["fonts/" + name]
    if "template.json" not in docs:  # showcase
        original = docs.get("showcase-fonts.txt")
        if original:
            html = html.replace("window.FONT_FACES = [];", original.decode("utf8"))
        return html
    source = docs["index.html"].decode("utf8")
    template = json.loads(docs["template.json"])
    if not template.get("grammar"):
        # Custom DOM, talking head and WebGL have media/clock edits in the imported page.
        fonts = re.search(r'<style id="om-fonts">.*?</style>', source, re.S)
        if fonts:
            html = html.replace("</head>", fonts[0] + "\n</head>")
        return html
    source = source.replace('src="vendor/', 'src="../../../shared/')
    source = re.sub(r'"assets/[^"]+\.(?:jpg|png|jpeg)"', '""', source)
    source = source.replace("<head>", "<head><script>window.__timelines={};</script>", 1)
    # Expose the native template duration, including pace and authored cue changes.
    bridge = """
<script>
const timeline = window.__timelines.film;
window.DUR = timeline.duration();
// GSAP timelines are thenable. Returning one would wait for playback to end.
window.seekTo = t => { timeline.time(Math.max(0, Math.min(window.DUR, t))); };
window.READY = false;
CLIP.booted.then(() => { window.READY = true; });
</script>"""
    return source.replace("</body>", bridge + "\n</body>")


def lemo_scene(aspect, docs, files):
    """Start an original treatment, never use a demo timeline as the new film."""
    w, h = (1080, 1920) if aspect == "9:16" else (1920, 1080)
    files["core/lib.js"] = docs["core/lib.js"]
    files["main.js"] = b"""// Author the new film here after TREATMENT.md. Use local imports.
import {seg} from './core/lib.js';
const canvas = document.querySelector('canvas'), ctx = canvas.getContext('2d');
window.DUR = 6;
window.render = t => {
  const progress = seg(t, 0, window.DUR);
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  // Replace this blank drawing with your style frame and action.
};
await document.fonts.ready;
window.READY = true;
"""
    return f"""<!doctype html><html data-aspect="{aspect}"><head>
<meta charset="utf-8"><meta name="viewport" content="width={w}, height={h}">
<style>body{{margin:0;overflow:hidden}}canvas{{display:block;width:100vw;height:100vh}}</style></head>
<body><canvas id="c" width="{w}" height="{h}"></canvas>
<script type="module">
import "./main.js";
if (!window.READY || !window.render || !(window.DUR > 0)) throw Error("Lemo scene not ready");
window.film = {{duration:window.DUR, frame:t=>window.render(t)}};
</script></body></html>"""


def mg_scene(aspect):
    """Start an original MG scene from the upstream style prompt, never a demo timeline."""
    w, h = (1080, 1920) if aspect == "9:16" else (1920, 1080)
    return f"""<!doctype html><html data-aspect="{aspect}"><head>
<meta charset="utf-8"><meta name="viewport" content="width={w}, height={h}">
<style>body{{margin:0;overflow:hidden}}canvas{{display:block;width:100vw;height:100vh}}</style></head>
<body><canvas id="c" width="{w}" height="{h}"></canvas>
<script type="module">
// Author the new film from authoring/STYLE.md (Creative seed + Signature features)
// and authoring/rubric.md. No bundled runtime: author directly with SVG / Canvas / WebGL.
// Keep frame(t) a pure function of t; no audio or captions in this page.
const canvas = document.querySelector('canvas'), ctx = canvas.getContext('2d');
window.DUR = 10;
window.film = {{
  duration: window.DUR,
  async frame(t) {{
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    // Replace this blank drawing with your style frame and motion.
  }}
}};
await document.fonts.ready;
window.__ready = true;
</script></body></html>"""


def technique(project, card):
    mg = card.startswith("mg-")
    if not re.fullmatch("(?:lemo|mg)-[a-z0-9_-]+", card):
        raise RuntimeError("仅 Lemo 与 mg-styles 提供技术参考")
    project = Path(project).resolve()
    if not mg and not (project / "TREATMENT.md").read_text("utf8").strip():
        raise RuntimeError("请先写本片的 TREATMENT.md")
    folder = project / "assets/art-direction" / card
    archive = json.loads((folder / "technique.json").read_text("utf8"))
    if not archive:
        raise RuntimeError("该卡没有可提取的原例技术源码")
    dest = folder / "technique"
    if not dest.resolve().is_relative_to(project):
        raise RuntimeError("超出项目范围")
    dest.mkdir(exist_ok=False)
    write_tree(dest, decode_files(archive))
    return {"technique": str(dest), "read": str(dest / "DEMO.md")}
