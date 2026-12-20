#!/usr/bin/env python3
"""Lightweight OpenFilm preview helper — stdlib only.

Wraps the local openfilm CLI for the preview-first workflow:
  studio   run the native OpenFilm Studio in the FOREGROUND (keep attached)
  look     graded acceptance by default (overview + one full-size frame/shot);
           --fast = contact sheet only; --strict = all full-size frames;
           with times = draw exactly those times
  open     start/reuse the persistent Studio and print the H5 preview URL
  serve    alias of `open`
  projects list projects that contain a film.html
  render   render the film to MP4, only with explicit --confirmed

`studio` is the default delivery for agents: start it as a long-running
background task and the native Studio page stays available across tool calls.
This is intentionally NOT an MCP server and installs no dependencies.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

SERVICE_API = "https://api.chutuhao.com/api/v1"
DEFAULT_OPENFILM = Path.home() / "bin" / ("openfilm.cmd" if os.name == "nt" else "openfilm")
OPENFILM = os.environ.get("OPENFILM_BIN", str(DEFAULT_OPENFILM))
PROJECTS = Path(os.environ.get("OPENFILM_PROJECTS", str(Path.home() / "Videos" / "OpenFilm" / "Projects")))
OPENFILM_HOME = Path(os.environ.get("OPENFILM_HOME", str(Path.home() / ".openfilm")))
RUN_FILE = OPENFILM_HOME / "run.json"
ENV = dict(os.environ)
ENV["OPENFILM_NO_BROWSER"] = "1"
ENV["TODO_PRODUCT_STUDIO_API_URL"] = SERVICE_API


def run(args, cwd=None, timeout=900):
    try:
        p = subprocess.run([OPENFILM] + args, cwd=cwd, env=ENV, capture_output=True,
                           text=True, timeout=timeout, encoding="utf-8", errors="replace")
        out = (p.stdout or "") + (p.stderr or "")
        return p.returncode, out.strip()
    except FileNotFoundError:
        return 127, ("openfilm not found. Run `python scripts/service.py doctor --fix`, "
                     "then set OPENFILM_BIN to your openfilm launcher if needed.")
    except subprocess.TimeoutExpired:
        return 124, "openfilm timed out."
    except Exception as e:
        return 1, str(e)


def studio_run():
    """Return a live Studio run record, or None."""
    try:
        data = json.loads(RUN_FILE.read_text(encoding="utf-8"))
        origin = data.get("origin")
        key = data.get("key")
        if not origin or not key:
            return None
        req = urllib.request.Request(f"{origin}/api/health")
        with urllib.request.urlopen(req, timeout=2) as res:
            body = json.loads(res.read().decode("utf-8", "replace"))
        if body.get("product") != "openfilm-studio":
            return None
        return data
    except Exception:
        return None


def wait_for_studio(timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        data = studio_run()
        if data:
            return data
        time.sleep(0.5)
    return None


def studio_open_url(live, project):
    """Ask Studio itself for the canonical project page URL.

    The native URL is `origin/open?key=...&to=/projects/<id>`, returned by
    POST /api/open. Never derive the preview address from CLI text or a
    film.html path: the only correct address is this `url` field.
    """
    if not live:
        return None
    origin = live.get("origin")
    key = live.get("key")
    if not origin or not key:
        return None
    payload = {"fallback": 0, "now": False, "pages": live.get("pages", 0)}
    if project:
        payload["path"] = str(Path(project).resolve())
    try:
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(f"{origin}/api/open", data=body,
                                     headers={"content-type": "application/json", "x-studio-key": key},
                                     method="POST")
        with urllib.request.urlopen(req, timeout=10) as res:
            data = json.loads(res.read().decode("utf-8", "replace"))
        url = data.get("url")
        if isinstance(url, str) and url.startswith("http"):
            return url
    except Exception:
        pass
    return None


def openfilm_module_from_cache():
    """Resolve an npx-installed OpenFilm when the launcher has no explicit path."""
    bases = []
    try:
        out = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True,
                             timeout=120, encoding="utf-8", errors="replace").stdout.strip()
        if out:
            bases.append(Path(out.splitlines()[-1]) / "openfilm")
    except Exception:
        pass
    cache = Path(os.environ.get("NPM_CONFIG_CACHE", str(Path.home() / "AppData" / "Local" / "npm-cache")))
    npx = cache / "_npx"
    if npx.is_dir():
        try:
            for child in sorted(npx.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
                bases.append(child / "node_modules" / "openfilm")
        except Exception:
            pass
    for base in bases:
        module = base / "bin" / "openfilm.mjs"
        if module.is_file():
            return module.resolve()
    return None


def openfilm_studio_entry():
    """The active OpenFilm's Studio supervisor entry, whatever version is installed.

    `openfilm open` spawns Studio detached and exits; a task runner that cleans
    up its children when the command returns kills it. Running this entry in the
    foreground lets a long-lived background task own the process instead.
    """
    launchers = [Path(OPENFILM)]
    found = shutil.which("openfilm", path=os.environ.get("PATH", ""))
    if found:
        launchers.append(Path(found))
    modules = []
    for launcher in launchers:
        if not launcher.is_file():
            continue
        if launcher.suffix.lower() in (".mjs", ".js"):
            modules.append(launcher.resolve())
            continue
        text = launcher.read_text(encoding="utf-8", errors="replace")
        match = re.search(r'OPENFILM_MJS\s*=\s*"?([^"\r\n]+)', text)
        if not match:
            match = re.search(r'([^\s"]*openfilm[^\s"]*\.mjs)', text)
        if not match:
            continue
        module = Path(match.group(1).strip())
        if not module.is_absolute():
            module = (launcher.parent / module).resolve()
        modules.append(module)
    for module in modules + [None]:
        if module is None:
            module = openfilm_module_from_cache()
        if not module or not module.is_file():
            continue
        main = module.parent.parent / "studio" / "server" / "main.mjs"
        if main.is_file():
            return main.resolve()
    return None


def preview_info(live, out="", project=""):
    # The canonical preview address comes from Studio's own /api/open `url`
    # field (e.g. http://127.0.0.1:4747/open?key=...&to=/projects/<id>).
    # Do NOT point people at film.html or a file path: that is not the Studio
    # page and cannot play or export the film.
    preview_url = studio_open_url(live, project)
    if not preview_url:
        # Last-resort fallback: the `Studio   <url>` line printed by `open`.
        match = re.search(r"Studio\s+(https?://\S+)", out)
        preview_url = match.group(1) if match else live.get("origin")
    origin = live.get("origin", "http://127.0.0.1:4747")
    print("\nPREVIEW_URL:", preview_url)
    print("PREVIEW_TYPE: native OpenFilm Studio page (same as desktop)")
    print("PREVIEW_STUDIO: persistent", origin)
    print("PREVIEW_KEEP: keep this task running; the native page stays available while it is attached.")
    print("EXPORT_HINT: export MP4 in the page, or explicitly ask the agent to render.")


def cmd_studio(project):
    """Keep the native Studio attached to this process (run as a background task)."""
    entry = openfilm_studio_entry()
    if not entry:
        print("error: cannot locate OpenFilm Studio entry; run `python scripts/service.py doctor --fix`")
        return 2

    live = studio_run()
    child = None
    if live:
        print("studio: reusing the already-running Studio (no second supervisor started).")
    else:
        node = shutil.which("node") or "node"
        log_path = OPENFILM_HOME / "logs" / "studio-foreground.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        env = dict(ENV)
        try:
            log = open(log_path, "a", encoding="utf-8")
            child = subprocess.Popen([node, str(entry)], env=env, stdin=subprocess.DEVNULL,
                                     stdout=log, stderr=subprocess.STDOUT)
        except Exception as e:
            print("error: could not start Studio in the foreground:", e)
            return 1
        live = wait_for_studio(60)
        if not live:
            print("error: Studio did not become ready; see", log_path)
            if child.poll() is None:
                child.terminate()
            return 1

    out = ""
    if project:
        code, out = run(["open", project])
        if out:
            print(out)
        if code != 0 and not studio_run():
            return code
    live = studio_run() or live
    preview_info(live, out, project)

    # Deliberately never return on our own: the caller's background task keeps
    # the Studio process alive for as long as the person needs the preview.
    while True:
        time.sleep(5)
        if child is not None and child.poll() is not None:
            print("error: Studio supervisor exited; rerun `preview.py studio`")
            return 1


def _look_images(out, project_dir):
    """Extract absolute image paths from `openfilm film look` output."""
    images = []
    for line in out.splitlines():
        text = line.strip()
        if text.startswith("→"):
            rel = text.lstrip("→ ").strip()
            if rel:
                images.append((project_dir / rel).resolve())
    return images


def parse_shot_intervals(project):
    """Read shot intervals from film.html iframe src="#t=start,end" at="start"."""
    film = Path(project) / "film.html"
    if not film.is_file():
        raise ValueError("film.html not found in project: " + str(project))
    text = film.read_text(encoding="utf-8", errors="replace")
    shots = []
    for index, tag in enumerate(re.findall(r"<iframe\b[^>]*>", text, re.I)):
        attrs = {k.lower(): v for k, _, v in
                 re.findall(r"([:\w-]+)\s*=\s*([\"'])(.*?)\2", tag, re.I | re.S)}
        src = attrs.get("src", "")
        at_match = re.search(r"-?\d+(?:\.\d+)?", attrs.get("at", ""))
        if not at_match:
            continue
        match = re.search(r"#t=(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)", src)
        if not match:
            continue
        start = float(at_match.group(0))
        duration = float(match.group(2)) - float(match.group(1))
        if duration <= 0:
            continue
        shots.append({
            "id": attrs.get("id") or f"s{index + 1}",
            "start": start,
            "end": start + duration,
        })
    if not shots:
        raise ValueError("cannot parse shot intervals: expected iframe src=\"...#t=start,end\" and at=\"start\"")
    shots.sort(key=lambda shot: shot["start"])
    return shots


def strict_sample_times(shots):
    """Full-size frames for acceptance: start, mid, fully expanded, near end."""
    labels = (("start", "开始"), ("mid", "中段"),
              ("expanded", "完全展开"), ("end", "结束前"))
    samples = []
    for shot in shots:
        start, end = float(shot["start"]), float(shot["end"])
        duration = end - start
        if duration <= 0:
            continue
        values = (
            start + min(0.15 * duration, 0.5),
            start + 0.5 * duration,
            end - min(0.3, 0.08 * duration),
            end - min(0.06, 0.02 * duration),
        )
        previous = start
        for (key, label), value in zip(labels, values):
            t = max(start, min(end, value))
            if t <= previous + 0.01:
                t = min(end, previous + 0.01)
            previous = t
            samples.append({
                "shot_id": shot["id"], "key": key, "label": label,
                "t": t, "time": f"{t:.2f}",
            })
    return samples


def expanded_sample_times(shots):
    """One full-size frame per shot: the fully-expanded stable frame.

    This is the frame most likely to show element overlap, so graded look
    spends its single full-size draw per shot here.
    """
    samples = []
    for shot in shots:
        start, end = float(shot["start"]), float(shot["end"])
        duration = end - start
        if duration <= 0:
            continue
        t = end - min(0.3, 0.08 * duration)
        t = max(start, min(end, t))
        samples.append({
            "shot_id": shot["id"], "key": "expanded", "label": "完全展开",
            "t": t, "time": f"{t:.2f}",
        })
    return samples


def cmd_look_strict(project):
    d = Path(project)
    if not d.is_dir():
        print("error: project folder not found:", project); return 2
    try:
        shots = parse_shot_intervals(d)
    except ValueError as exc:
        print("error:", exc); return 2
    samples = strict_sample_times(shots)
    out_dir = d / "look-strict"
    out_dir.mkdir(exist_ok=True)
    print(f"STRICT LOOK: {len(shots)} shots, {len(samples)} full-size frames")
    frame_labels, images, failed = [], [], False
    for sample in samples:
        code, out = run(["film", "look", sample["time"]], cwd=str(d), timeout=300)
        print(out)
        if code != 0:
            failed = True
            continue
        found = _look_images(out, d)
        if not found:
            print(f"error: no image path returned for {sample['shot_id']} {sample['time']}s")
            failed = True
            continue
        source = found[0]
        suffix = source.suffix or ".png"
        target = out_dir / f"{sample['shot_id']}-{sample['key']}-{sample['time']}s{suffix}"
        shutil.copy2(source, target)
        images.append(target)
        frame_labels.append(f"{sample['shot_id']} {sample['label']} {sample['time']}s -> {target}")
    print("\nFRAMES:")
    for line in frame_labels:
        print(line)
    print("\nIMAGES:")
    for image in images:
        print(str(image))
    if failed:
        print("\n(strict look had failures)")
        return 1
    return 0


def cmd_look_graded(project, fast=False):
    """Graded acceptance: one whole-film sheet, then one full-size frame/shot.

    A single `film look` costs ~13-16s because each call restarts the process,
    reloads the film and runs the double-draw check. Drawing many full-size
    frames per shot is therefore slow. Graded look spends exactly one full-size
    draw per shot on the frame most likely to reveal overlap (fully expanded),
    after a cheap whole-film contact sheet covers rhythm and gross layout.
    """
    d = Path(project)
    if not d.is_dir():
        print("error: project folder not found:", project); return 2
    try:
        shots = parse_shot_intervals(d)
    except ValueError as exc:
        print("error:", exc); return 2

    out_dir = d / "look-graded"
    out_dir.mkdir(exist_ok=True)
    mode = "FAST" if fast else "GRADED"
    print(f"{mode} LOOK: {len(shots)} shots")

    # Step 1: one whole-film contact sheet. Also runs the double-draw check.
    code, out = run(["film", "look"], cwd=str(d), timeout=300)
    print(out)
    if code != 0:
        print("error: overview look failed"); return 1
    found = _look_images(out, d)
    overview = None
    if found:
        source = found[0]
        target = out_dir / ("overview" + (source.suffix or ".png"))
        shutil.copy2(source, target)
        overview = target
        print("\nOVERVIEW:")
        print(f"  whole-film sheet -> {overview}")
    else:
        print("error: no image path returned for overview"); return 1

    if fast:
        print("\n(fast look: contact sheet only, no full-size frames)")
        return 0

    # Step 2: one full-size fully-expanded frame per shot.
    samples = expanded_sample_times(shots)
    print(f"\n{mode} LOOK step 2: {len(samples)} full-size expanded frames")
    frame_labels, images, failed = [], [], False
    for sample in samples:
        code, out = run(["film", "look", sample["time"]], cwd=str(d), timeout=300)
        print(out)
        if code != 0:
            failed = True
            continue
        found = _look_images(out, d)
        if not found:
            print(f"error: no image path returned for {sample['shot_id']} {sample['time']}s")
            failed = True
            continue
        source = found[0]
        suffix = source.suffix or ".jpg"
        target = out_dir / f"{sample['shot_id']}-expanded-{sample['time']}s{suffix}"
        shutil.copy2(source, target)
        images.append(target)
        frame_labels.append(f"{sample['shot_id']} {sample['label']} {sample['time']}s -> {target}")
    print("\nFRAMES:")
    for line in frame_labels:
        print(line)
    print("\nIMAGES:")
    for image in images:
        print(str(image))
    if failed:
        print("\n(graded look had failures)")
        return 1
    return 0


def cmd_look(project, times="", strict=False, fast=False):
    d = Path(project)
    if not d.is_dir():
        print("error: project folder not found:", project); return 2
    if strict:
        return cmd_look_strict(project)
    if fast:
        return cmd_look_graded(project, fast=True)
    # Default: graded acceptance (overview + one full-size frame per shot).
    if not times:
        return cmd_look_graded(project)
    args = ["film", "look"] + times.split()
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

    preview_info(live, out, project)
    return code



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


def cmd_projects(args):
    """List the configured project library without starting Studio or the gateway."""
    parser = argparse.ArgumentParser(prog="preview.py projects")
    parser.add_argument("limit", nargs="?", type=int, default=None)
    parser.add_argument("--all", action="store_true", help="return every project")
    parser.add_argument("--json", action="store_true", help="machine-readable result")
    options = parser.parse_args(args)
    if options.limit is not None and options.limit <= 0:
        parser.error("limit must be positive")
    if options.all and options.limit is not None:
        parser.error("choose either --all or a limit")
    rows = []
    try:
        if PROJECTS.is_dir():
            for d in PROJECTS.iterdir():
                film = d / "film.html"
                if d.is_dir() and film.is_file():
                    try:
                        # Film edits may not change the directory mtime.
                        changed = max(d.stat().st_mtime, film.stat().st_mtime)
                        rows.append((changed, d.name, str(d.resolve())))
                    except FileNotFoundError:
                        continue  # project disappeared during enumeration
        elif PROJECTS.exists():
            raise NotADirectoryError(str(PROJECTS))
    except OSError as exc:
        print(f"error: cannot list project library: {exc}", file=sys.stderr)
        return 1
    rows.sort(key=lambda row: (-row[0], row[1].casefold(), row[2]))
    selected = rows if options.all else rows[:options.limit or 20]
    if options.json:
        print(json.dumps({
            "root": str(PROJECTS.resolve()),
            "total": len(rows),
            "returned": len(selected),
            "projects": [
                {"index": i, "name": name, "path": path,
                 "modified_at": datetime.fromtimestamp(stamp, timezone.utc).isoformat()}
                for i, (stamp, name, path) in enumerate(selected, 1)
            ],
        }, ensure_ascii=False, indent=2))
    else:
        for _, name, path in selected:
            print(f"{name}\t{path}")
        if not rows:
            print("no projects with film.html found")
    return 0

def main():
    # A background task captures stdout instead of giving us a TTY. Without
    # line buffering the preview URL would stay in the buffer and the caller
    # could not open the page until the process exits.
    try:
        sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    except Exception:
        pass
    if len(sys.argv) < 2:
        print(__doc__); return 2
    cmd = sys.argv[1]
    a = sys.argv[2:]
    if cmd in ("projects", "studio", "open", "serve"):
        # Shared cache with service.py; only an available-update notice goes to stderr.
        try:
            from service import auto_update_check
            auto_update_check(announce_only=True)
        except Exception:
            pass  # optional reminder must not block local project handling
    if cmd == "studio":
        return cmd_studio(a[0] if a else "")
    if cmd == "look":
        strict = "--strict" in a
        fast = "--fast" in a
        rest = [arg for arg in a if arg not in ("--strict", "--fast")]
        return cmd_look(rest[0] if rest else ".", rest[1] if len(rest) > 1 else "", strict, fast)
    if cmd in ("open", "serve"):
        return cmd_open(a[0]) if a else (print("error: project required"), 2)[1]
    if cmd == "render":
        return cmd_render(a[0], a[1:]) if a else (print("error: project required"), 2)[1]
    if cmd == "projects":
        return cmd_projects(a)
    print("unknown command:", cmd); return 2


if __name__ == "__main__":
    sys.exit(main())
