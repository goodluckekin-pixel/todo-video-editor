"""Authenticated read-only client for the Todo Studio art-direction service.

The design grammar library lives on the backend; updating it does not require
republishing this skill. First use requires user confirmation as described in
SKILL.md's usage notice. Credentials are read from the local OpenFilm settings
written by `service.py login` and are never bundled with this skill.
"""
import argparse
import native_engines as native
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

DEFAULT_BASE = "https://api.chutuhao.com/api/v1/art-direction"
BASE_ENV = "ART_DIRECTION_API"
TOKEN_ENV = "ART_DIRECTION_TOKEN"
INDEX_ENV = "ART_DIRECTION_INDEX"
SETTINGS_FILE = Path(os.environ.get("OPENFILM_HOME", str(Path.home() / ".openfilm"))) / "providers.json"
TIMEOUT = 30


def base_url():
    return os.environ.get(BASE_ENV, DEFAULT_BASE).rstrip("/")


def index_cache():
    return Path(os.environ.get(INDEX_ENV, str(Path.home() / ".openfilm" / "art-direction-index.json")))


def bearer_token():
    token = os.environ.get(TOKEN_ENV, "").strip()
    if token:
        return token
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    key = (data.get("keys") or {}).get("platform")
    return key.strip() if isinstance(key, str) else ""


def request(method, path, payload=None, timeout=TIMEOUT):
    url = base_url() + path
    token = bearer_token()
    if not token:
        raise RuntimeError("未找到授权凭据，请先运行 `python scripts/service.py login` 完成 Todo Studio 设备授权，"
                           "或设置 ART_DIRECTION_TOKEN")
    data = None
    headers = {
        "User-Agent": "todo-video-editor",
        "Accept": "application/json",
        "Authorization": "Bearer " + token,
    }
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            body = json.loads(res.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        try:
            body = json.loads(detail)
        except ValueError:
            body = {}
        err = body.get("error") or {}
        if exc.code in (401, 403):
            raise RuntimeError(f"授权失败（HTTP {exc.code} {err.get('code', '')}）："
                               "请运行 `python scripts/service.py login` 重新完成 Todo Studio 设备授权")
        if exc.code == 404:
            raise RuntimeError(f"HTTP 404: {err.get('code', 'request_failed')} {err.get('message', '')}；"
                               "若整个美术指导接口不存在，请确认 Todo Studio 后端已部署 /api/v1/art-direction/*，"
                               "或用 ART_DIRECTION_API 指向自建后端".strip())
        raise RuntimeError(f"HTTP {exc.code}: {err.get('code', 'request_failed')} {err.get('message', '')}".strip())
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(f"美术指导服务不可用（{url}）：{exc}") from exc
    if not body.get("ok", False):
        err = body.get("error") or {}
        raise RuntimeError(f"{err.get('code', 'request_failed')}: {err.get('message', '请求失败')}")
    return body.get("data", {})


def cmd_index(args):
    params = "?brief=1" if args.brief else ""
    data = request("GET", "/index" + params)
    if args.out:
        target = Path(args.out)
    elif not args.no_cache:
        target = index_cache()
    else:
        target = None
    if target:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(data.get("index", {}), ensure_ascii=False,
                                     separators=(",", ":")), encoding="utf-8")
        print(f"catalog cached: {target} ({data.get('index', {}).get('count', 0)} cards)", file=sys.stderr)
    index = data.get("index", {})
    return {"count": index.get("count", 0), "cache": str(target) if target else None}


def cmd_catalog(_args):
    return request("GET", "/catalog")


def cmd_resolve(args):
    params = {"limit": str(args.limit)}
    if args.query:
        params["query"] = args.query
    if args.scene:
        params["scenes"] = args.scene
    if args.delivery:
        params["delivery"] = args.delivery
    data = request("GET", "/resolve?" + urllib.parse.urlencode(params))
    for candidate in data.get("candidates", []):
        candidate.pop("grammar", None)
        candidate.pop("description", None)
    return data


def cmd_package(args):
    data = request("GET", "/packages/" + urllib.parse.quote(args.card_id, safe=""))
    pkg = data["package"]
    # Never dump multi-megabyte base64 modules into the agent's context.
    pkg["runtimePaths"] = sorted(pkg.pop("files", {}))
    pkg["nativePaths"] = sorted(pkg.pop("native", {}))
    pkg["spec"] = {k: v for k, v in pkg["spec"].items() if k not in ("grammar", "aesthetic")}
    return data


def adapt(html, aspect, files):
    """Keep the renderer intact. Only adapt paths, canvas size and the time driver."""
    w, h = (1080, 1920) if aspect == "9:16" else (1920, 1080)
    if "window.DEMO" in html and ("mg/cues.json" in files or "renderAt" in html):
        engine = "mg-styles-15"
        for name in ("cues.json", "film.js", "CREDITS.txt"):
            if f"mg/{name}" in files:
                html = html.replace(f"'./{name}'", f"'./mg/{name}'").replace(f'"./{name}"', f'"./mg/{name}"')
        required = set(re.findall(r'''["']\./(mg/[^"']+)["']''', html))
        required.add("mg/cues.json")
        html = html.replace("<html", f'<html data-aspect="{aspect}"', 1)
        html = html.replace("</body>", """<script>
window.film = {
  duration: window.DEMO.duration,
  async frame(t) {
    if (!window.__ready) throw Error("Case runtime not ready");
    await window.renderAt(t);
  }
};
</script></body>""")
        duration = re.search(r"window\.DEMO\s*=\s*\{[^}]*?\bduration\s*:\s*([\d.]+)", html)
    elif "/core/runtime/stage.js" in html:
        engine = "explainer"
        required = {"explainer/bridge.js", "explainer/runtime/stage.js"}
        html = html.replace("<html", f'<html data-aspect="{aspect}"', 1)
        for old, new in [("/core/runtime/stage.js", "bridge.js"),
                         ("/core/runtime/", "runtime/"),
                         ("/node_modules/three/build/", "vendor/"),
                         ("/node_modules/three/examples/jsm/", "vendor/jsm/")]:
            html = html.replace(old, "./explainer/" + new)
        html = re.sub(r"new (\w+)\.WebGLRenderer\(", r"filmRenderer(\1.WebGLRenderer,", html)
        html = html.replace('<script type="module">', '<script type="module">\nimport {filmRenderer} from "./explainer/bridge.js";', 1)
        required.update(re.findall(r'''["']\./(explainer/[^"']+\.js)["']''', html))
        duration = re.search(r"\bduration\s*[:=]\s*([\d.]+)", html, re.I)
    elif "window.seekTo" in html and "../../../shared/" in html:
        engine = "shared"
        required = set(re.findall(r'''["'](?:\.\./){3}(shared/[^"']+)["']''', html))
        html = html.replace("../../../shared/", "./shared/")
        html = html.replace("<html", f'<html data-aspect="{aspect}"', 1)
        if "shared/clip/clip.js" in required:
            if not any(k.startswith("assets/fonts/") for k in files):
                raise RuntimeError("缺少 Huashu 原生模板字体")
            html = re.sub(r'data-width="\d+"', f'data-width="{w}"', html)
            html = re.sub(r'data-height="\d+"', f'data-height="{h}"', html)
            html = re.sub(r'width=\d+,\s*height=\d+', f'width={w}, height={h}', html)
        elif aspect == "9:16":
            raise RuntimeError("该自定义页面需手动重排竖屏，请先用 16:9 准备原例并提取组件，禁止直接拉伸")
        duration = re.search(r"window\.DUR\s*=\s*([\d.]+)", html)
        if "window.DUR = timeline.duration()" in html:
            duration = re.search(r'"id"\s*:\s*"duration"[^}]*?"default"\s*:\s*([\d.]+)', html)
        html = html.replace("</body>", """<script>
window.film = {
  duration: window.DUR,
  async frame(t) {
    if (window.CLIP?.booted) await window.CLIP.booted;
    await document.fonts.ready;
    if (!window.READY) throw Error("Case runtime not ready");
    await window.seekTo(t);
  }
};
</script></body>""")
    else:
        raise RuntimeError("无法识别案例运行时，请核对该卡的组件和依赖")
    if required - files.keys():
        raise RuntimeError("缺少组件依赖 " + ", ".join(sorted(required - files.keys())))
    if not duration or float(duration[1]) <= 0:
        raise RuntimeError("未识别原例时长")
    film = (f'<!doctype html><meta name="viewport" content="width={w}, height={h}">'
            f'<style>body{{margin:0}}iframe{{border:0;width:{w}px;height:{h}px}}</style>'
            f'<section><iframe id="reference" src="scene.html#t=0,{duration[1]}" at="0"></iframe></section>')
    return engine, html, film


def prepare(pkg, project, aspect):
    card = pkg["spec"]["cardId"]
    if not re.fullmatch(r"[a-z0-9_-]+", card):
        raise RuntimeError("案例 ID 不合法")
    files = native.decode_files(pkg.get("files", {}))
    if any(not name.startswith(("explainer/", "shared/", "mg/")) for name in files):
        raise RuntimeError("无效运行时路径")
    engine, docs = native.entry(pkg)
    files["LICENSE"] = docs["LICENSE"]
    film = None
    source_aspect = aspect
    if engine == "lemo-opuscar":
        scene = native.lemo_scene(aspect, docs, files)
        techniques = {k.removeprefix("technique/"): v for k, v in pkg["native"].items()
                      if k.startswith("technique/")}
        files["technique.json"] = json.dumps(techniques).encode()
    elif engine == "mg-styles-15":
        techniques = {k.removeprefix("technique/"): v for k, v in pkg["native"].items()
                      if k.startswith("technique/")}
        files["technique.json"] = json.dumps(techniques).encode()
        html = pkg["component"]["html"]
        if html:
            demo_files = native.decode_files(techniques)
            for name, data in demo_files.items():
                if name in ("cues.json", "film.js", "CREDITS.txt"):
                    files["mg/" + name] = data
            source_aspect = "16:9"
            _, scene, film = adapt(html, source_aspect, files)
        else:
            scene = native.mg_scene(aspect)
    else:
        html = pkg["component"]["html"]
        if engine == "huashu-motion":
            html = native.huashu_scene(html, docs, files)
            if "shared/clip/clip.js" not in html:
                source_aspect = "16:9"
        _, scene, film = adapt(html, source_aspect, files)
    root = Path(project).resolve()
    dest = root / "assets" / "art-direction" / card
    if not dest.resolve().is_relative_to(root):
        raise RuntimeError("组件目录超出项目范围")
    if dest.exists():
        raise RuntimeError(f"保留已有组件，请直接复用 {dest}；需要新副本时指定独立项目目录")
    # Keep the reference across agent shell invocations with isolated temp dirs.
    cache = SETTINGS_FILE.parent / "cache" / "art-direction"
    cache.mkdir(parents=True, exist_ok=True)
    ref = Path(tempfile.mkdtemp(prefix=f"{card}-", dir=cache)) if film else None
    files["scene.html"] = scene.encode()
    if ref:
        native.write_tree(ref, files)
        (ref / "film.html").write_text(film, encoding="utf8")
    for k, v in docs.items():
        if not k.startswith(("technique/", "fonts/")):
            files["authoring/" + k] = v
    guide = {k: v for k, v in pkg.items() if k not in ("native", "files", "component")}
    # Search summaries are not authoring instructions.
    guide["spec"] = {k: v for k, v in guide["spec"].items() if k not in ("grammar", "aesthetic")}
    guide.update(aspect=aspect, sourceAspect=source_aspect, reference=str(ref) if ref else None)
    files["guide.json"] = json.dumps(guide, ensure_ascii=False, indent=2).encode()
    dest.mkdir(parents=True, exist_ok=False)
    native.write_tree(dest, files)
    style_file = ("template.json" if "template.json" in docs else "index.html") if engine == "huashu-motion" else "STYLE.md"
    result = {"mode": engine, "editable": str(dest / "scene.html"),
              "read": str(dest / "authoring/SKILL.md"), "style": str(dest / "authoring" / style_file),
              "guide": str(dest / "guide.json")}
    if ref:
        result["reference"] = str(ref)
    elif engine == "mg-styles-15":
        result["next"] = "先读 authoring/STYLE.md 的提示词与 authoring/template.md、authoring/rubric.md，在 scene.html 按 window.film = {duration, frame} 独立创作本片；有原例的卡可按需运行 technique 提取技术源码。"
    else:
        result["next"] = "先读 AGENTS.md、DIRECTOR.md，写项目 TREATMENT.md，再按需运行 technique。main.js 是待创作的空场景。"
    if source_aspect != aspect:
        result["layout"] = "该自定义模板的原例为横屏，按目标比例手动重新布局，禁止拉伸"
    return result


def cmd_prepare(args):
    pkg = request("GET", "/packages/" + urllib.parse.quote(args.card_id, safe=""))["package"]
    if pkg["spec"]["cardId"] != args.card_id:
        raise RuntimeError("服务返回的卡片与请求不符")
    result = prepare(pkg, args.project, args.aspect)
    if args.look and "reference" in result:
        print(json.dumps(result, ensure_ascii=False), file=sys.stderr, flush=True)
        proc = subprocess.run([sys.executable, "-X", "utf8", str(Path(__file__).with_name("preview.py")),
                               "look", result["reference"], "--fast"], stdout=sys.stderr)
        if proc.returncode:
            raise RuntimeError("原例抽帧失败，已保留组件与原例，请检查依赖并单独重试 look")
        result["overview"] = str(Path(result["reference"]) / "look-graded" / "overview.png")
    return result


def cmd_validate(args):
    if args.file == "-":
        html = sys.stdin.read()
    else:
        html = Path(args.file).read_text(encoding="utf-8")
    return request("POST", "/validate", {"cardId": args.card_id, "html": html})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p_index = sub.add_parser("index", help="拉取全量示例目录 JSON（选型前先调用）")
    p_index.add_argument("--brief", action="store_true", help="目录已为轻量索引，此参数保留兼容")
    p_index.add_argument("--out", help="保存目录 JSON 到指定路径")
    p_index.add_argument("--no-cache", action="store_true", help="不写入本地目录缓存")
    p_index.set_defaults(run=cmd_index)
    sub.add_parser("catalog", help="查询库内目录统计").set_defaults(run=cmd_catalog)
    p_resolve = sub.add_parser("resolve", help="按场景/形态/关键词选出库内候选")
    p_resolve.add_argument("--query", default="", help="主题词或信息形状")
    p_resolve.add_argument("--scene", default="", help="使用场景，逗号分隔")
    p_resolve.add_argument("--delivery", default="", help="解说形态")
    p_resolve.add_argument("--limit", type=int, default=5, choices=range(1, 6))
    p_resolve.set_defaults(run=cmd_resolve)
    p_package = sub.add_parser("package", help="获取指定库内卡的完整美术指导包")
    p_package.add_argument("card_id")
    p_package.set_defaults(run=cmd_package)
    p_prepare = sub.add_parser("prepare", help="准备原例与独立可编辑组件，不修改项目时间线")
    p_prepare.add_argument("card_id")
    p_prepare.add_argument("--project", required=True)
    p_prepare.add_argument("--aspect", required=True, choices=["16:9", "9:16"])
    p_prepare.add_argument("--look", action="store_true", help="抽取原版参考帧")
    p_prepare.set_defaults(run=cmd_prepare)
    technique = sub.add_parser("technique", help="完成 TREATMENT.md 后提取 Lemo 原例绘制技术")
    technique.add_argument("card_id")
    technique.add_argument("--project", required=True)
    technique.set_defaults(run=lambda args: native.technique(args.project, args.card_id))
    p_validate = sub.add_parser("validate", help="校验改写后的镜头代码")
    p_validate.add_argument("card_id")
    p_validate.add_argument("--file", required=True, help="镜头 HTML 路径，- 表示 stdin")
    p_validate.set_defaults(run=cmd_validate)
    args = parser.parse_args()
    try:
        print(json.dumps(args.run(args), ensure_ascii=False, indent=2))
    except (RuntimeError, OSError, ValueError, KeyError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
