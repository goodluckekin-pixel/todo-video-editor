#!/usr/bin/env python3
"""Lightweight OpenFilm preview helper — stdlib only.

Wraps the local openfilm CLI for the preview-first workflow:
  look     draw frames / contact sheet, print the saved image paths
  open     start/reuse the persistent Studio and print the H5 preview URL
  serve    alias of `open`
  projects list projects that contain a film.html
  render   render the film to MP4, only with explicit --confirmed

This is intentionally NOT an MCP server and installs no dependencies.
"""
import base64
import json
import mimetypes
import os
import re
import sys
import time
from pathlib import Path

# Use the same executable, environment and Studio session as service.py.
from service import read_run as studio_run, run_openfilm as run

PROJECTS = Path(os.environ.get("OPENFILM_PROJECTS", str(Path.home() / "Videos" / "OpenFilm" / "Projects")))


def wait_for_studio(timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        data = studio_run()
        if data:
            return data
        time.sleep(0.5)
    return None


def cmd_look(project, times):
    d = Path(project)
    if not d.is_dir():
        print("error: project folder not found:", project); return 2
    args = ["film", "look"] + (times.split() if times else [])
    code, out = run(args, cwd=str(d), timeout=300)
    print(out)
    # images are the lines beginning with an arrow
    imgs = [ln.lstrip("→ ").strip() for ln in out.splitlines() if ln.strip().startswith("→")]
    if imgs:
        print("\nIMAGES:")
        for im in imgs:
            p = (d / im).resolve()
            print(str(p))
    if code != 0:
        print("\n(openfilm exited", code, ")")
    return code


def cmd_open(project):
    """Start or reuse a persistent Studio; never stop it when this command exits."""
    code, out = run(["open", project])
    print(out)
    live = wait_for_studio()
    if not live:
        print("error: Studio did not become ready; preview URL is not usable")
        return 1

    urls = re.findall(r"https?://[^\s]+", out)
    preview_url = urls[0] if urls else live.get("origin")
    origin = live.get("origin", "http://127.0.0.1:4747")

    print("\nPREVIEW_URL:", preview_url)
    print("PREVIEW_STUDIO: persistent", origin)
    print("PREVIEW_KEEP: Studio stays running after this command exits. Do not stop it before the user finishes previewing.")
    print("EXPORT_HINT: the user can export MP4 in the page, or explicitly ask the agent to render.")
    return code


STANDALONE_HTML = r'''<!doctype html>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title>
<style>
  html,body{margin:0;background:#0e1117;color:#e8ecf3;font-family:system-ui,"Microsoft YaHei",sans-serif}
  .wrap{max-width:1200px;margin:0 auto;padding:16px}
  .stage{position:relative;aspect-ratio:16/9;background:#000;overflow:hidden;border-radius:10px}
  canvas{width:100%;height:100%;display:block}
  .bar{display:flex;align-items:center;gap:12px;margin-top:14px}
  button{background:#2757e8;color:#fff;border:0;border-radius:8px;padding:9px 18px;font-size:15px;cursor:pointer}
  button:disabled{opacity:.5;cursor:default}
  input[type=range]{flex:1;accent-color:#2757e8}
  .time{font-variant-numeric:tabular-nums;font-size:14px;min-width:110px;text-align:right}
  .hint{margin-top:10px;font-size:13px;color:#9aa7bd;line-height:1.6}
</style>
<div class="wrap">
  <div class="stage"><canvas id="film" width="1920" height="1080"></canvas></div>
  <div class="bar">
    <button id="play">▶ 播放</button>
    <input id="seek" type="range" min="0" max="1000" value="0">
    <span class="time" id="time">0:00 / 0:00</span>
  </div>
  <div class="hint">
    这是自包含预览：画面、脚本与配音都内嵌在本文件里，不依赖任何本地服务，关闭后重新打开依旧可用。<br>
    如需导出 MP4，请让 agent 明确执行 render。
  </div>
</div>
<script>
/* ---- time.js (inlined) ---- */
__TIME_JS__
/* ---- film drawing (inlined from original scene) ---- */
__FILM_JS__
/* ---- audio inlined as data URIs ---- */
const AUDIO = __AUDIO_JSON__;
/* ---- player ---- */
(function(){
  const cv = document.getElementById('film');
  if (!cv.getContext) return;
  // The original post.html selects `document.querySelector('canvas')` and draws
  // on it at load time. Make sure it targets our canvas.
  const ctx = cv.getContext('2d');
  const duration = (typeof end !== 'undefined' ? end :
                    (window.film && window.film.duration) || 94.882);
  const draw = (typeof window !== 'undefined' && window.film && window.film.frame)
    ? window.film.frame : (t)=>{};

  const audios = AUDIO.map(function(a){
    const el = new Audio(a.src);
    el.preload = 'auto';
    return {at:a.at, el:el};
  });
  const playBtn = document.getElementById('play');
  const seek = document.getElementById('seek');
  const timeEl = document.getElementById('time');
  let t = 0, playing = false, last = 0, raf = 0;

  function fmt(s){
    s = Math.max(0, Math.floor(s));
    return Math.floor(s/60) + ':' + String(s%60).padStart(2,'0');
  }
  function syncAudio(){
    for (const a of audios){
      const rel = t - a.at;
      if (rel >= 0 && rel < a.el.duration){
        if (Math.abs(a.el.currentTime - rel) > 0.25){
          try { a.el.currentTime = rel; } catch(e){}
        }
        if (playing && a.el.paused){ a.el.play().catch(function(){}); }
      } else {
        if (!a.el.paused) a.el.pause();
      }
    }
  }
  function paint(){
    try { draw(t); } catch(e){}
    seek.value = String(Math.round(t / duration * 1000));
    timeEl.textContent = fmt(t) + ' / ' + fmt(duration);
  }
  function loop(now){
    if (!playing) return;
    if (!last) last = now;
    t += (now - last) / 1000;
    last = now;
    if (t >= duration){ t = duration; stop(); }
    syncAudio(); paint();
    raf = requestAnimationFrame(loop);
  }
  function start(){
    if (playing) return;
    if (t >= duration) t = 0;
    playing = true; last = 0;
    playBtn.textContent = '⏸ 暂停';
    syncAudio();
    raf = requestAnimationFrame(loop);
  }
  function stop(){
    playing = false;
    playBtn.textContent = '▶ 播放';
    if (raf) cancelAnimationFrame(raf);
    raf = 0;
    for (const a of audios){ if (!a.el.paused) a.el.pause(); }
  }
  playBtn.addEventListener('click', function(){ playing ? stop() : start(); });
  seek.addEventListener('input', function(){
    t = Number(seek.value)/1000*duration;
    syncAudio(); paint();
  });
  paint();
  window.addEventListener('beforeunload', stop);
})();
</script>
'''


def build_standalone(project, out=None):
    """Build one self-contained HTML: JS + audio inlined, no server needed."""
    d = Path(project).resolve()
    film = d / "film.html"
    if not film.is_file():
        print("error: project has no film.html:", d)
        return None, 2

    film_text = film.read_text(encoding="utf-8", errors="replace")
    iframe = re.search(r'<iframe[^>]+src=["\']([^"\']+)', film_text, re.I)
    scene_rel = iframe.group(1).split("#")[0] if iframe else "post.html"
    scene_file = (d / scene_rel).resolve()
    if not scene_file.is_file():
        print("error: scene not found:", scene_file)
        return None, 2

    scene_text = scene_file.read_text(encoding="utf-8", errors="replace")

    # Inline all external scripts referenced by the scene (e.g. time.js).
    def inline_script(match):
        attrs = match.group(1)
        src = re.search(r'src=["\']([^"\']+)', attrs, re.I)
        if src:
            dep = (scene_file.parent / src.group(1)).resolve()
            if dep.is_file():
                return "<script>\n" + dep.read_text(encoding="utf-8", errors="replace") + "\n</script>"
        return match.group(0)

    scene_html = re.sub(r'<script([^>]*)>', lambda m: inline_script(m) if re.search(r'src=', m.group(1), re.I) else m.group(0), scene_text, flags=re.I)

    # Collect inline script bodies; the scene's drawing code defines window.film.
    scripts = re.findall(r'<script[^>]*>(.*?)</script>', scene_html, re.S | re.I)
    film_js = "\n".join(s.strip() for s in scripts if s.strip())

    # Original post.html selects document.querySelector('canvas') at load; our
    # canvas has id="film" and is the only canvas, so that still works.
    film_js = film_js.replace("window.film", "window.film")

    # Audio clips with their start times from film.html.
    clips = []
    for m in re.finditer(r'<audio\s+at=["\']([\d.]+)["\'][^>]*src=["\']([^"\']+)["\'][^>]*>', film_text, re.I):
        at, src = m.group(1), m.group(2)
        f = (d / src).resolve()
        if not f.is_file():
            continue
        mime = mimetypes.guess_type(str(f))[0] or "audio/mpeg"
        b64 = base64.b64encode(f.read_bytes()).decode("ascii")
        clips.append({"at": float(at), "src": f"data:{mime};base64,{b64}"})

    audio_json = json.dumps(clips, ensure_ascii=False, separators=(",", ":"))

    html = (STANDALONE_HTML
            .replace("__TITLE__", d.name)
            .replace("__TIME_JS__", "")
            .replace("__FILM_JS__", film_js)
            .replace("__AUDIO_JSON__", audio_json))

    if out:
        target = Path(out).resolve()
        if target.is_dir():
            target = target / (d.name + "-preview.html")
    else:
        target = d / "preview-standalone.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html, encoding="utf-8")
    return target, 0


def cmd_standalone(project, out=None):
    target, code = build_standalone(project, out)
    if code != 0:
        return code
    print("PREVIEW_FILE:", target)
    print("PREVIEW_TYPE: standalone (no server, persists after agent task ends)")
    print("PREVIEW_HINT: open this local HTML in the built-in preview panel; it is self-contained and always available.")
    return 0


def cmd_render(project, extra):
    """Render MP4 only when the caller explicitly confirms user intent."""
    if "--confirmed" not in extra:
        print("error: MP4 export is disabled by default.")
        print("Give the user the preview URL first. Render only after the user explicitly asks to export/render MP4,")
        print("then rerun with --confirmed, e.g. render <project> --confirmed --fps 30 --loudness -14")
        return 2
    extra = [x for x in extra if x != "--confirmed"]

    d = Path(project)
    if not d.is_dir():
        print("error: project folder not found:", project); return 2
    code, out = run(["film", "render"] + extra, cwd=str(d), timeout=900)
    print(out)
    return code


def cmd_projects(limit):
    rows = []
    if PROJECTS.is_dir():
        for d in PROJECTS.iterdir():
            if d.is_dir() and (d / "film.html").exists():
                rows.append((d.stat().st_mtime, d.name, str(d)))
    rows.sort(reverse=True)
    for _, name, path in rows[:int(limit)]:
        print(f"{name}\t{path}")
    if not rows:
        print("no projects with film.html found")
    return 0


def main():
    if len(sys.argv) < 2:
        print(__doc__); return 2
    cmd = sys.argv[1]
    a = sys.argv[2:]
    if cmd == "look":
        return cmd_look(a[0] if a else ".", a[1] if len(a) > 1 else "")
    if cmd in ("open", "serve"):
        return cmd_open(a[0]) if a else (print("error: project required"), 2)[1]
    if cmd == "standalone":
        if not a:
            print("error: project required"); return 2
        out = a[1] if len(a) > 1 else None
        return cmd_standalone(a[0], out)
    if cmd == "render":
        return cmd_render(a[0], a[1:]) if a else (print("error: project required"), 2)[1]
    if cmd == "projects":
        return cmd_projects(a[0] if a else "20")
    print("unknown command:", cmd); return 2


if __name__ == "__main__":
    sys.exit(main())
