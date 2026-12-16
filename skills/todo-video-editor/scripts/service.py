#!/usr/bin/env python3
"""Preset OpenFilm service wrapper.

The service address and provider are fixed for this skill:

  TODO_PRODUCT_STUDIO_API_URL = https://api.chutuhao.com/api/v1
  provider                    = platform

Users should not configure keys or providers by hand. This wrapper calls the
built-in OpenFilm `platform` provider through `openfilm media get --via platform`.

Sign-in talks directly to the fixed service (api.chutuhao.com) with the Todos
device authorization flow, then writes the long-lived key into OpenFilm's own
providers.json. No OpenFilm source change and no local Studio are required to
log in.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
import zipfile
from pathlib import Path

SERVICE_API = "https://api.chutuhao.com/api/v1"
SERVICE_STUDIO = f"{SERVICE_API}/studio"
PROVIDER = "platform"

# Device authorization flow on the fixed service. These are the same endpoints
# OpenFilm's desktop `openfilm` sign-in uses, called directly by this skill.
AUTH_DEVICE_START = f"{SERVICE_API}/auth/todo/device"
AUTH_DEVICE_TOKEN = f"{SERVICE_API}/auth/todo/device/token"
AUTH_STUDIO_KEY = f"{SERVICE_API}/todo/studio-key"
LOGIN_TIMEOUT_SECONDS = 300

SKILL_VERSION = "0.3.5"
SKILL_NAME = "todo-video-editor"
SKILL_SOURCE_DIR = Path(__file__).resolve().parents[1]
SOURCE_META_FILE = SKILL_SOURCE_DIR / ".source.json"
UPDATE_MANIFEST_ENV = "TODO_VIDEO_EDITOR_UPDATE_MANIFEST"
DEFAULT_OPENFILM = Path.home() / "bin" / ("openfilm.cmd" if os.name == "nt" else "openfilm")
OPENFILM = os.environ.get("OPENFILM_BIN", str(DEFAULT_OPENFILM))
OPENFILM_HOME = Path(os.environ.get("OPENFILM_HOME", str(Path.home() / ".openfilm")))

RUNTIME_DIR = Path(os.environ.get("TODO_VIDEO_EDITOR_RUNTIME", str(Path.home() / ".todo-video-editor" / "runtime")))
RUNTIME_BIN = RUNTIME_DIR / "bin"
RUNTIME_CACHE = RUNTIME_DIR / "cache"
RUNTIME_BINS_FILE = RUNTIME_DIR / "bin-paths.json"
if os.name == "nt":
    DEFAULT_SHIM = Path.home() / "bin" / "openfilm.cmd"
else:
    DEFAULT_SHIM = Path.home() / ".local" / "bin" / "openfilm"


def todo_resources():
    """Locate the installed Todo runtime. An explicit override is useful for custom installs."""
    override = os.environ.get("TODO_VIDEO_EDITOR_RESOURCES")
    if not override and (os.environ.get("OPENFILM_BIN") or sys.platform != "darwin"):
        return None
    candidates = [Path(override).expanduser()] if override else [
        Path("/Applications/Todo.app/Contents/Resources"),
        Path.home() / "Applications/Todo.app/Contents/Resources",
    ]
    for root in candidates:
        package = root / "app.asar.unpacked/node_modules/openfilm"
        if ((package / "bin/openfilm.mjs").is_file()
                and (package / "plugins/platform/platform.mjs").is_file()
                and (root / "runtime/node" / NODE_NAME).is_file()):
            return root.resolve()
    return None


NODE_NAME = "node.exe" if os.name == "nt" else "node"
TODO_RESOURCES = todo_resources()
# A stock Studio may already be running. Share the library, never its run record or credentials.
STUDIO_HOME = OPENFILM_HOME / "todo-video-editor" if TODO_RESOURCES else OPENFILM_HOME
RUN_FILE = STUDIO_HOME / "run.json"
SETTINGS_FILE = STUDIO_HOME / "providers.json"


def extra_bin_dirs():
    dirs = [RUNTIME_BIN]
    if TODO_RESOURCES:
        dirs[:0] = [TODO_RESOURCES / "runtime" / name for name in ("node", "ffmpeg")]
    try:
        data = json.loads(RUNTIME_BINS_FILE.read_text(encoding="utf-8"))
    except Exception:
        data = []
    if isinstance(data, list):
        for item in data:
            p = Path(item)
            if p.is_dir() and p not in dirs:
                dirs.append(p)
    return dirs


def runtime_path_env():
    parts = [str(p) for p in extra_bin_dirs()]
    parts.append(os.environ.get("PATH", ""))
    return os.pathsep.join(parts)


def sync_os_path():
    os.environ["PATH"] = runtime_path_env()


def add_runtime_bin(path):
    path = Path(path).resolve()
    if not path.is_dir():
        return
    data = []
    try:
        loaded = json.loads(RUNTIME_BINS_FILE.read_text(encoding="utf-8"))
        if isinstance(loaded, list):
            data = [x for x in loaded if x != str(path)]
    except Exception:
        pass
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    data.insert(0, str(path))
    RUNTIME_BINS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    sync_os_path()


def base_env():
    env = dict(os.environ)
    env["PATH"] = runtime_path_env()
    env["TODO_PRODUCT_STUDIO_API_URL"] = SERVICE_API
    env["OPENFILM_NO_BROWSER"] = "1"
    # The address is fixed for this skill; do not let a stale override split it.
    env.pop("OPENFILM_PLATFORM_URL", None)
    if TODO_RESOURCES:
        env["OPENFILM_HOME"] = str(STUDIO_HOME)
        env.setdefault("OPENFILM_SHARED_HOME", str(OPENFILM_HOME))
        env["OPENFILM_ENABLE_LEGACY"] = "0"
        env["OPENFILM_NO_UPDATE_CHECK"] = "1"
        env.pop("OPENFILM_PLUGINS", None)
        env.pop("OPENFILM_API_KEY", None)
        browser = TODO_RESOURCES / "runtime/ms-playwright"
        if browser.is_dir():
            env["PLAYWRIGHT_BROWSERS_PATH"] = str(browser)
    return env


def openfilm_path():
    if TODO_RESOURCES:
        return str(TODO_RESOURCES / "app.asar.unpacked/node_modules/openfilm/bin/openfilm.mjs")
    if Path(OPENFILM).exists():
        return OPENFILM
    found = shutil.which("openfilm", path=runtime_path_env())
    if found:
        return found
    raise RuntimeError("openfilm CLI not found. Run `python scripts/service.py doctor --fix`.")


def run_command(cmd, cwd=None, env=None, timeout=900, quiet=False):
    cmd = [str(x) for x in cmd]
    use_env = env or base_env()
    exe = cmd[0]
    if os.path.isabs(exe) or (os.sep in exe) or (os.altsep and os.altsep in exe):
        resolved = exe
    else:
        resolved = shutil.which(exe, path=use_env.get("PATH", ""))
    if resolved:
        cmd = [resolved] + cmd[1:]
    if not quiet:
        print("$", " ".join(cmd))
    try:
        p = subprocess.run(cmd, cwd=cwd, env=use_env, capture_output=True, text=True,
                           timeout=timeout, encoding="utf-8", errors="replace")
        out = ((p.stdout or "") + (p.stderr or "")).strip()
        if not quiet and out:
            print(out)
        return p.returncode, out
    except FileNotFoundError:
        msg = f"command not found: {cmd[0]}"
        if not quiet:
            print(msg)
        return 127, msg
    except subprocess.TimeoutExpired:
        msg = f"command timed out: {cmd[0]}"
        if not quiet:
            print(msg)
        return 124, msg
    except Exception as e:
        msg = str(e)
        if not quiet:
            print(msg)
        return 1, msg


def run_openfilm(args, cwd=None, timeout=900):
    try:
        cmd = [openfilm_path()] + args
        if TODO_RESOURCES:
            cmd.insert(0, str(TODO_RESOURCES / "runtime/node" / NODE_NAME))
        p = subprocess.run(cmd, cwd=cwd, env=base_env(),
                           capture_output=True, text=True, timeout=timeout,
                           encoding="utf-8", errors="replace")
        return p.returncode, ((p.stdout or "") + (p.stderr or "")).strip()
    except FileNotFoundError:
        return 127, "openfilm CLI not found. Run `python scripts/service.py doctor --fix`."
    except subprocess.TimeoutExpired:
        return 124, "openfilm timed out."
    except Exception as e:
        return 1, str(e)


def http_json(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "todo-video-editor"})
    with urllib.request.urlopen(req, timeout=timeout) as res:
        return json.loads(res.read().decode("utf-8", "replace"))


def service_post(url, payload=None, headers=None, timeout=30):
    """POST JSON to the fixed service. Returns (status_code, parsed_body).

    HTTP errors are returned rather than raised: the device flow needs the raw
    status (e.g. 428 = authorization pending) to decide what to do next.
    """
    body = json.dumps(payload if payload is not None else {}).encode("utf-8")
    head = {"User-Agent": "todo-video-editor", "content-type": "application/json"}
    if headers:
        head.update(headers)
    req = urllib.request.Request(url, data=body, headers=head, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            raw = res.read().decode("utf-8", "replace")
            return res.status, json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(raw) if raw.strip() else {}
        except Exception:
            return e.code, {"error": {"message": raw.strip()[:300]}}
    except Exception as e:
        return 0, {"error": {"message": str(e)}}


def service_post_bearer(url, token, timeout=15):
    """POST with an Authorization header to exchange an access token for a key."""
    req = urllib.request.Request(
        url, data=b"", method="POST",
        headers={"User-Agent": "todo-video-editor", "authorization": f"Bearer {token}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            raw = res.read().decode("utf-8", "replace")
            return res.status, json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(raw) if raw.strip() else {}
        except Exception:
            return e.code, {"error": {"message": raw.strip()[:300]}}
    except Exception as e:
        return 0, {"error": {"message": str(e)}}


def account_id(key):
    """OpenFilm's accountId(): sha256('account\\n' + key), first 16 hex chars."""
    return hashlib.sha256(("account\n" + str(key)).encode("utf-8")).hexdigest()[:16]


def download_file(url, dest, timeout=120):
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    print(f"downloading: {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "todo-video-editor"})
    with urllib.request.urlopen(req, timeout=timeout) as res:
        with part.open("wb") as f:
            shutil.copyfileobj(res, f)
    part.replace(dest)
    return dest


def version_tuple(text):
    nums = re.findall(r"\d+", str(text or ""))
    return tuple(int(x) for x in nums[:3]) if nums else (0,)


def node_version():
    found = shutil.which("node", path=runtime_path_env())
    if not found:
        return None, None
    code, out = run_command([found, "--version"], env=base_env(), quiet=True)
    if code != 0:
        return None, found
    return version_tuple(out), found


def has_tool(name):
    return bool(shutil.which(name, path=runtime_path_env()))


def fix_node():
    ver, found = node_version()
    if ver and ver >= (22, 18, 0):
        print(f"node: ok ({'.'.join(map(str, ver))})")
        return True
    print("node: missing or older than 22.18; installing a local LTS runtime")
    if os.name != "nt":
        print("fix: automatic Node install is only implemented on Windows here.")
        print("     Install Node 22.18+ from https://nodejs.org and rerun doctor --fix.")
        return False
    try:
        data = http_json("https://nodejs.org/dist/index.json")
        candidates = [x for x in data if x.get("lts") and version_tuple(x.get("version")) >= (22, 18, 0)]
        if not candidates:
            raise RuntimeError("no Node 22.18+ LTS release found")
        tag = candidates[0]["version"]
        url = f"https://nodejs.org/dist/{tag}/node-{tag}-win-x64.zip"
        zpath = download_file(url, RUNTIME_CACHE / f"node-{tag}-win-x64.zip")
        target = RUNTIME_DIR / "node"
        target.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zpath) as zf:
            zf.extractall(target)
        root = target / f"node-{tag}-win-x64"
        if not (root / "node.exe").is_file():
            roots = [p.parent for p in target.rglob("node.exe")]
            if not roots:
                raise RuntimeError("Node zip did not contain node.exe")
            root = roots[0]
        add_runtime_bin(root)
        ver, found = node_version()
        print(f"node: installed ({'.'.join(map(str, ver)) if ver else 'unknown'} at {root})")
        return bool(ver)
    except Exception as e:
        print(f"node: install failed ({e})")
        return False


def fix_ffmpeg():
    if has_tool("ffmpeg") and has_tool("ffprobe"):
        print("ffmpeg/ffprobe: ok")
        return True
    print("ffmpeg/ffprobe: missing; installing a local FFmpeg build")
    if os.name != "nt":
        print("fix: automatic FFmpeg install is only implemented on Windows here.")
        print("     Install ffmpeg and ffprobe, then rerun doctor --fix.")
        return False
    try:
        url = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
        zpath = download_file(url, RUNTIME_CACHE / "ffmpeg-release-essentials.zip")
        target = RUNTIME_DIR / "ffmpeg"
        target.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zpath) as zf:
            zf.extractall(target)
        RUNTIME_BIN.mkdir(parents=True, exist_ok=True)
        copied = []
        for name in ("ffmpeg.exe", "ffprobe.exe"):
            if not has_tool(name):
                found = next(target.rglob(name), None)
                if not found:
                    raise RuntimeError(f"FFmpeg zip did not contain {name}")
                shutil.copy2(found, RUNTIME_BIN / name)
                copied.append(name)
        sync_os_path()
        ok = has_tool("ffmpeg") and has_tool("ffprobe")
        print(f"ffmpeg/ffprobe: installed ({', '.join(copied) if copied else 'already present'})")
        return ok
    except Exception as e:
        print(f"ffmpeg/ffprobe: install failed ({e})")
        return False


def shell_quote(value):
    s = str(value)
    return f'"{s}"' if (" " in s or not s) else s


def write_openfilm_shim(command):
    DEFAULT_SHIM.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        target = DEFAULT_SHIM
        line = " ".join(shell_quote(x) for x in command)
        target.write_text(f"@echo off\n{line} %*\n", encoding="utf-8")
    else:
        target = DEFAULT_SHIM
        line = " ".join(shell_quote(x) for x in command)
        target.write_text(f"#!/bin/sh\nexec {line} \"$@\"\n", encoding="utf-8")
        target.chmod(target.stat().st_mode | 0o111)
    return target


def openfilm_global_bin():
    code, out = run_command(["npm", "prefix", "-g"], env=base_env(), timeout=120, quiet=True)
    if code != 0 or not out.strip():
        return None
    prefix = Path(out.strip().splitlines()[-1])
    names = ["openfilm.cmd", "openfilm.exe", "openfilm"]
    candidates = [prefix / "bin" / n for n in names] + [prefix / n for n in names]
    for p in candidates:
        if p.is_file():
            return p
    return None


def install_openfilm():
    global OPENFILM
    try:
        exe = openfilm_path()
        print(f"openfilm: ok ({exe})")
        return True
    except Exception:
        pass
    print("openfilm: missing; installing the CLI")
    if not fix_node():
        return False
    code, _ = run_command(["npm", "install", "-g", "openfilm@latest", "--no-audit", "--no-fund"],
                          env=base_env(), timeout=1200)
    found = openfilm_global_bin()
    if found:
        shim = write_openfilm_shim([found])
        print(f"openfilm: installed ({found}); shim: {shim}")
    else:
        # npx caches the package after the first run, so this is still a one-time download.
        npx = shutil.which("npx", path=runtime_path_env()) or "npx"
        shim = write_openfilm_shim([npx, "-y", "openfilm@latest"])
        print(f"openfilm: npm global bin not found; using npx shim: {shim}")
    OPENFILM = str(shim)
    try:
        exe = openfilm_path()
        print(f"openfilm: ok ({exe})")
        return True
    except Exception as e:
        print(f"openfilm: install failed ({e})")
        return False


def parse_doctor_problems(out):
    problems = []
    capture = False
    for line in out.splitlines():
        s = line.strip()
        if s == "To fix:":
            capture = True
            continue
        if capture:
            if s and not line.startswith("  "):
                capture = False
                continue
            if s:
                problems.append(s)
    return problems


def fix_browser():
    print("browser: downloading/starting via `openfilm open` (about 100 MB on first use)")
    code, out = run_openfilm(["open"], timeout=900)
    if out:
        print(out)
    if code == 0:
        print("browser: ok")
        return True
    print(f"browser: failed to start/download ({code})")
    return False


def fix_runtime_from_doctor():
    code, out = run_openfilm(["doctor"], timeout=180)
    print("openfilm runtime after install:")
    if out:
        print(out)
    problems = parse_doctor_problems(out)
    if not problems:
        print("fix: openfilm runtime has no reported problems")
        return True
    ok = True
    for problem in problems:
        label, _, message = problem.partition(":")
        low = (label + " " + message).lower()
        print(f"fix runtime problem: {problem}")
        if "node" in low:
            ok = fix_node() and ok
        elif "ffmpeg" in low or "ffprobe" in low:
            ok = fix_ffmpeg() and ok
        elif "browser" in low:
            ok = fix_browser() and ok
        elif "npm" in low:
            print("fix: npm/registry problem cannot be downloaded by this skill; check network or proxy.")
            ok = False
        else:
            print("fix: this problem is not auto-fixable; follow the doctor hint.")
            ok = False
    if code != 0:
        print("fix: rerun `openfilm doctor` after the actions above.")
    return ok


def fix_skill_installs():
    src = Path(__file__).resolve().parents[1]
    targets = [
        Path.home() / ".workbuddy" / "skills" / "todo-video-editor",
        OPENFILM_HOME / "skills-installed" / "todo-video-editor",
    ]
    library_skill = find_library_skill()
    if library_skill and library_skill.parent not in targets:
        targets.append(library_skill.parent)
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", ".backup-*", "*.bak", "*.bak-*")
    for dest in targets:
        try:
            if dest.resolve() == src.resolve():
                continue
        except Exception:
            pass
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, dest, ignore=ignore, dirs_exist_ok=True)
        print(f"skill: synced {dest}")


def read_run():
    try:
        run = json.loads(RUN_FILE.read_text(encoding="utf-8"))
    except Exception:
        return None
    origin = run.get("origin")
    key = run.get("key")
    if not key or not re.fullmatch(r"http://127\.0\.0\.1:[0-9]+", origin or ""):
        return None
    try:
        req = urllib.request.Request(f"{origin}/api/health")
        with urllib.request.urlopen(req, timeout=2) as res:
            body = json.loads(res.read().decode("utf-8", "replace"))
        if body.get("product") != "openfilm-studio":
            return None
    except Exception:
        return None
    return run


def api(method, path, payload=None, timeout=10):
    run = read_run()
    if not run:
        raise RuntimeError("Studio is not running. Start it with `openfilm open`.")
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"x-studio-key": run.get("key", "")}
    if body is not None:
        headers["content-type"] = "application/json"
    req = urllib.request.Request(f"{run['origin']}{path}", data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            raw = res.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            msg = json.loads(raw).get("error")
        except Exception:
            msg = raw.strip()
        raise RuntimeError(f"Studio API {method} {path} failed ({e.code}): {msg}")
    except Exception as e:
        raise RuntimeError(f"Studio API {method} {path} failed: {e}")
    try:
        return json.loads(raw) if raw.strip() else {}
    except Exception:
        return {"text": raw.strip()}


def ensure_studio():
    run = read_run()
    if run:
        return run
    code, out = run_openfilm(["open"], timeout=90)
    if code not in (0,):
        raise RuntimeError(f"Could not start Studio ({code}):\n{out}")
    for _ in range(60):
        run = read_run()
        if run:
            return run
        time.sleep(0.5)
    raise RuntimeError("Studio did not become ready. Check `openfilm doctor`.")


def settings_snapshot():
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except Exception:
        data = {}
    if not isinstance(data, dict):
        data = {}
    keys = data.get("keys") if isinstance(data.get("keys"), dict) else {}
    sealed_data = data.get("sealed") if isinstance(data.get("sealed"), dict) else {}
    sealed = sealed_data.get("keys") if isinstance(sealed_data.get("keys"), dict) else {}
    return {
        "platform_plain": bool(keys.get("platform")),
        "platform_sealed": bool(sealed.get("platform")),
        "platform_expired": bool(data.get("expiredPlatformAccount")),
        "signin_plain": bool(keys.get("openfilm")),
        "signin_sealed": bool(sealed.get("openfilm")),
        "use": data.get("use") or {},
    }


def check_capabilities():
    try:
        req = urllib.request.Request(f"{SERVICE_STUDIO}/capabilities")
        with urllib.request.urlopen(req, timeout=8) as res:
            body = json.loads(res.read().decode("utf-8", "replace"))
        data = body.get("data") if isinstance(body, dict) and body.get("data") is not None else body
        verbs = sorted((data or {}).get("verbs", {}).keys()) if isinstance(data, dict) else []
        print(f"capabilities: ok ({len(verbs)} verbs)")
        print("verbs:", ", ".join(verbs) if verbs else "none")
        return 0
    except Exception as e:
        print("capabilities: FAILED")
        print(str(e))
        return 1


def cmd_status():
    print(f"service_api: {SERVICE_API}")
    print(f"provider:    {PROVIDER}")
    print(f"studio home: {STUDIO_HOME}")
    try:
        openfilm_path()
        print("openfilm:    ok")
    except Exception as e:
        print(f"openfilm:    FAILED ({e})")
        return 1
    run = read_run()
    print(f"studio:      {run['origin']}" if run else "studio:      not running")
    snap = settings_snapshot()
    if snap["platform_plain"] and not snap["platform_expired"]:
        platform = "yes"
    elif snap["platform_plain"] and snap["platform_expired"]:
        platform = "expired (run login again)"
    elif snap["platform_sealed"]:
        platform = "sealed (desktop app only)"
    else:
        platform = "no"
    if snap["signin_plain"]:
        signin = "yes"
    elif snap["signin_sealed"]:
        signin = "sealed (desktop app only)"
    else:
        signin = "no"
    print(f"platform key: {platform}")
    print(f"account sign-in: {signin}")
    if not snap["platform_plain"]:
        print("hint: run `python scripts/service.py doctor --fix` once for this skill.")
    return check_capabilities()


def find_library_skill():
    here = Path(__file__).resolve()
    rel = Path("packages") / "openfilm" / "library" / "skills" / "todo-video-editor" / "SKILL.md"
    for base in [here.parent] + list(here.parents):
        candidate = base / rel
        if candidate.is_file():
            return candidate
    return None


def check_skill_installs():
    workbuddy = Path.home() / ".workbuddy" / "skills" / "todo-video-editor" / "SKILL.md"
    openfilm = OPENFILM_HOME / "skills-installed" / "todo-video-editor" / "SKILL.md"
    library = find_library_skill()
    missing = []
    print(f"skill workbuddy: {'ok' if workbuddy.is_file() else f'MISSING ({workbuddy})'}")
    print(f"skill openfilm:  {'ok' if openfilm.is_file() else f'MISSING ({openfilm})'}")
    if not workbuddy.is_file():
        missing.append("WorkBuddy skill install is missing")
    if not openfilm.is_file():
        missing.append("OpenFilm skill install is missing")
    if library:
        print(f"skill library:   ok ({library})")
    else:
        print("skill library:   not visible from this path (source copy not required at runtime)")
    return missing


def cmd_doctor(project="."):
    """Full local runtime check. Does not install, sign in, or generate media."""
    issues = []
    print(f"== todo-video-editor doctor {SKILL_VERSION} ==")
    print(f"python:      ok ({sys.version.split()[0]})")

    try:
        exe = openfilm_path()
        print(f"openfilm:    ok ({exe})")
    except Exception as e:
        print(f"openfilm:    FAILED ({e})")
        print("hint: run `python scripts/service.py doctor --fix`")
        print("doctor: NOT READY")
        return 1

    code, out = run_openfilm(["doctor"], timeout=180)
    print("openfilm runtime:")
    if code == 0:
        for line in out.splitlines():
            s = line.strip()
            if s.startswith(("✓", "✗", "⚠")) or s.startswith("Nothing to fix") or s.startswith("Problems in the last"):
                print(f"  {s}")
        if "Nothing to fix." not in out:
            issues.append("openfilm doctor did not report 'Nothing to fix'")
    else:
        issues.append(f"openfilm doctor exited {code}")
        print(out)

    d = Path(project).resolve()
    if project == ".":
        print("project:     not checked (pass --project <folder> to check film.html)")
    elif d.is_dir() and (d / "film.html").is_file():
        print(f"project:     ok ({d})")
    else:
        issues.append(f"project has no film.html: {d}")
        print(f"project:     FAILED ({d})")

    run = read_run()
    print(f"studio:      {run['origin']}" if run else "studio:      not running (ok for look/render; models will start it)")

    snap = settings_snapshot()
    if snap["platform_plain"] and not snap["platform_expired"]:
        print("platform key: ok (plain, usable by CLI Studio)")
    elif snap["platform_plain"] and snap["platform_expired"]:
        print("platform key: expired")
        issues.append("run `python scripts/service.py login` again")
    elif snap["platform_sealed"]:
        print("platform key: sealed (desktop app only)")
        issues.append("run `python scripts/service.py doctor --fix` once for this skill")
    else:
        print("platform key: missing")
        issues.append("run `python scripts/service.py doctor --fix` once")

    if check_capabilities() != 0:
        issues.append("fixed service /studio/capabilities is not reachable")

    issues.extend(check_skill_installs())

    if issues:
        print("doctor: NEEDS ACTION")
        for one in issues:
            print(f"  - {one}")
        return 1
    print("doctor: OK")
    return 0


def cmd_fix(project=".", no_login=False):
    """Install missing runtime pieces, then log in when needed, then re-run doctor."""
    print(f"== todo-video-editor fix {SKILL_VERSION} ==")
    print("fix: missing runtimes will be downloaded into", RUNTIME_DIR)

    if not fix_node():
        print("fix: Node is still unavailable")
    if not fix_ffmpeg():
        print("fix: FFmpeg is still unavailable")
    if not install_openfilm():
        print("fix: openfilm CLI is still unavailable")

    if has_tool("openfilm") or openfilm_path_exists():
        fix_runtime_from_doctor()
    else:
        print("fix: skipping openfilm runtime repair because the CLI is unavailable")

    fix_skill_installs()

    if no_login:
        print("fix: login skipped (--no-login)")
    else:
        snap = settings_snapshot()
        if snap["platform_plain"] and not snap["platform_expired"]:
            print("fix: platform key already usable")
        else:
            print("fix: platform key missing/sealed/expired; starting api.chutuhao.com device login")
            rc = cmd_login(force=True)
            if rc != 0:
                print("fix: login was not completed")

    print("fix: final check")
    return cmd_doctor(project)


def openfilm_path_exists():
    try:
        return bool(openfilm_path())
    except Exception:
        return False


def cmd_models():
    """Show the preset provider's live verbs/models from Studio.

    The CLI listing path does not start Studio and cannot open keys sealed by
    the desktop app, so it can misleadingly say "nothing is connected". This
    command asks Studio itself, where the signed-in provider is available.
    """
    ensure_studio()
    state = api("GET", "/api/providers", timeout=20)
    provider = None
    for p in (state.get("providers") or []):
        if p.get("id") == PROVIDER:
            provider = p
            break
    if not provider:
        print("error: platform provider is not available in this OpenFilm build")
        return 1
    print(f"provider: {provider.get('id')} ({provider.get('name')})")
    print(f"source:   {provider.get('source') or 'not connected'}")
    print(f"verbs:    {', '.join(provider.get('verbs') or [])}")
    print("models:")
    print(json.dumps(provider.get("models") or {}, ensure_ascii=False, indent=2))
    if not provider.get("source"):
        print("hint: run `python scripts/service.py doctor --fix` once.")
        return 1
    return 0


def strip_flag(args, name):
    flag = f"--{name}"
    out = []
    i = 0
    while i < len(args):
        if args[i] == flag:
            i += 1
            if i < len(args) and not args[i].startswith("--"):
                i += 1
            continue
        out.append(args[i])
        i += 1
    return out


def cmd_get(project, args):
    if not args:
        print("error: media verb required, e.g. get tts --text '你好' --voice 'zh_female'")
        return 2
    d = Path(project).resolve()
    if not d.is_dir():
        print("error: project folder not found:", d)
        return 2
    args = strip_flag(args, "via") + ["--via", PROVIDER]
    code, out = run_openfilm(["media", "get"] + args, cwd=str(d), timeout=900)
    print(out)
    return code


def write_device_keys(refresh_token, email, studio_key):
    """Persist device-flow credentials into OpenFilm's own providers.json.

    A plain key wins over a sealed one of the same provider, so writing
    `keys.platform` here makes the platform provider usable by the CLI Studio
    without touching any OpenFilm source file.
    """
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        data = {}
    if not isinstance(data, dict) or any(not isinstance(data.get(k, {}), dict) for k in ("keys", "accounts")):
        raise ValueError("invalid providers.json")

    keys = data.setdefault("keys", {})
    keys["openfilm"] = refresh_token
    keys["platform"] = studio_key

    accounts = data.setdefault("accounts", {})
    if email:
        accounts["openfilm"] = email
        accounts["platform"] = email
    else:
        accounts.pop("openfilm", None)
        accounts.pop("platform", None)

    # Match OpenFilm's own sign-in bookkeeping.
    data["expiredPlatformAccount"] = None
    data["platformKeyAccount"] = account_id(refresh_token)
    off = data.get("off")
    data["off"] = [x for x in off if isinstance(x, str) and x not in ("openfilm", "platform")] if isinstance(off, list) else []

    SETTINGS_FILE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Create privately from the start, and only replace the old session after a complete write.
    tmp = tempfile.NamedTemporaryFile(dir=SETTINGS_FILE.parent, mode="w", encoding="utf-8", delete=False)
    try:
        with tmp:
            json.dump(data, tmp, indent=2, ensure_ascii=False)
        os.replace(tmp.name, SETTINGS_FILE)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def cmd_login(force=False, open_browser=True):
    """Sign in directly against api.chutuhao.com with the device flow.

    No local Studio and no OpenFilm source change are involved. The long-lived
    studio key is written into the selected runtime's providers.json.
    """
    snap = settings_snapshot()
    if not force and snap["platform_plain"] and not snap["platform_expired"]:
        print("already signed in; platform key is present and usable.")
        return 0

    print(f"== todo-video-editor login {SKILL_VERSION} ==")
    print(f"service: {SERVICE_API}")

    status, body = service_post(AUTH_DEVICE_START, {}, timeout=20)
    device = body.get("data") if isinstance(body, dict) else None
    if (not 200 <= status < 300 or not isinstance(device, dict)
            or not isinstance(device.get("device_code"), str)
            or not isinstance(device.get("verification_url"), str)):
        print(f"login: could not start device authorization ({status})")
        return 1

    device_code = device["device_code"]
    verification_url = device["verification_url"]
    if not re.match(r"^https://(?:[a-z0-9-]+\.)*chutuhao\.com/", verification_url, re.I):
        print("login: 未收到有效的图度授权地址。")
        return 1
    try:
        interval = max(1, int(device.get("interval") or 3))
    except Exception:
        interval = 3

    # The activation URL contains a one-time code. Print it only for manual sign-in.
    opened = False
    if open_browser:
        try:
            opened = webbrowser.open(verification_url)
        except (OSError, webbrowser.Error):
            pass
    if not opened:
        print("请在浏览器打开下面的图度地址并完成授权：")
        print(verification_url)
    print("请在浏览器完成图度授权（最长 5 分钟）。", flush=True)

    deadline = time.monotonic() + LOGIN_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        time.sleep(min(interval, max(0, deadline - time.monotonic())))
        if time.monotonic() >= deadline:
            break
        status, body = service_post(AUTH_DEVICE_TOKEN, {"device_code": device_code}, timeout=20)
        data = body.get("data") if isinstance(body, dict) and isinstance(body.get("data"), dict) else {}
        refresh_token = data.get("refresh_token")
        if status == 200 and isinstance(refresh_token, str) and refresh_token:
            access_token = data.get("access_token") if isinstance(data.get("access_token"), str) else None
            user = data.get("user") if isinstance(data.get("user"), dict) else {}
            email = user.get("email") if isinstance(user.get("email"), str) else None

            studio_key = None
            if access_token:
                for _ in range(2):
                    kstatus, kbody = service_post_bearer(AUTH_STUDIO_KEY, access_token, timeout=15)
                    kd = kbody.get("data") if isinstance(kbody, dict) and isinstance(kbody.get("data"), dict) else {}
                    if 200 <= kstatus < 300 and isinstance(kd.get("key"), str) and kd["key"].strip():
                        studio_key = kd["key"]
                        break
                    if kstatus in (0, 500, 502, 503, 504):
                        time.sleep(1)
                        continue
                    print(f"login: studio-key exchange failed ({kstatus})")
                    break

            if not studio_key:
                print("login: 未取得可用的 Studio 凭据，原有登录状态未改动。请稍后重试。")
                return 1

            try:
                write_device_keys(refresh_token, email, studio_key)
            except (OSError, ValueError):
                print("login: 无法保存图度登录状态，请检查文件格式和权限。", SETTINGS_FILE)
                return 1
            print("login: 登录完成；platform key 已写入", SETTINGS_FILE)
            return 0 if settings_snapshot()["platform_plain"] else 1
        err = body.get("error") if isinstance(body, dict) else None
        err_code = err.get("code") if isinstance(err, dict) else None
        if status in (428, 429) or err_code in ("authorization_pending", "slow_down"):
            if status == 429 or err_code == "slow_down":
                interval = min(interval + 2, 10)
            continue
        print(f"login: device authorization failed ({status})")
        return 1
    print("login: 等待授权超时，请重试 `python scripts/service.py login`。")
    return 1


def source_update_manifest():
    """Read the update manifest configured in this skill's .source.json."""
    try:
        meta = json.loads(SOURCE_META_FILE.read_text(encoding="utf-8"))
    except Exception:
        return None
    update = meta.get("update") or {}
    if isinstance(update, str):
        return update
    return update.get("manifest")


def manifest_location(explicit=None):
    return explicit or os.environ.get(UPDATE_MANIFEST_ENV) or source_update_manifest()


def is_url(location):
    return bool(re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", str(location)))


def location_to_path(location):
    text = str(location)
    if text.startswith("file://"):
        return Path(urllib.request.url2pathname(urllib.parse.urlparse(text).path))
    return Path(text)


def read_text_location(location, timeout=30):
    text = str(location)
    if text.startswith("http://") or text.startswith("https://"):
        req = urllib.request.Request(text, headers={"User-Agent": "todo-video-editor-update"})
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return res.read().decode("utf-8", "replace")
    return location_to_path(text).read_text(encoding="utf-8")


def resolve_update_ref(ref, manifest):
    ref = str(ref)
    if is_url(ref):
        return ref
    manifest_text = str(manifest)
    if manifest_text.startswith("http://") or manifest_text.startswith("https://"):
        return urllib.parse.urljoin(manifest_text, ref)
    if manifest_text.startswith("file://"):
        base = location_to_path(manifest_text)
    else:
        base = Path(manifest_text)
    return str((base.parent / ref).resolve())


def extract_archive(archive, target):
    archive = Path(archive)
    target.mkdir(parents=True, exist_ok=True)
    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as zf:
            zf.extractall(target)
        return
    name = archive.name.lower()
    if name.endswith((".tar.gz", ".tgz", ".tar.bz2", ".tbz2", ".tar.xz", ".txz", ".tar")):
        with tarfile.open(archive) as tf:
            try:
                tf.extractall(target, filter="data")
            except TypeError:
                tf.extractall(target)
        return
    raise RuntimeError(f"unsupported update package: {archive}")


def fetch_update_package(manifest, manifest_source, stage):
    ref = manifest.get("package") or manifest.get("archive") or manifest.get("url")
    if not ref:
        raise RuntimeError("update manifest has no package/archive/url field")
    resolved = resolve_update_ref(ref, manifest_source)
    stage.mkdir(parents=True, exist_ok=True)

    if str(resolved).startswith("http://") or str(resolved).startswith("https://"):
        suffix = ".tar.gz" if ".tar.gz" in str(resolved).lower() or ".tgz" in str(resolved).lower() else ".zip"
        dest = RUNTIME_CACHE / "updates" / f"{SKILL_NAME}-{manifest['version']}{suffix}"
        download_file(resolved, dest)
        extract_archive(dest, stage)
        return stage

    local = location_to_path(resolved)
    if local.is_dir():
        shutil.copytree(local, stage / "package", dirs_exist_ok=True)
        return stage / "package"
    if local.is_file():
        extract_archive(local, stage)
        return stage
    raise RuntimeError(f"update package not found: {resolved}")


def find_skill_root(stage):
    candidates = []
    for skill_file in Path(stage).rglob("SKILL.md"):
        root = skill_file.parent
        if any(part.startswith(".backup-") for part in root.parts):
            continue
        score = 0
        if root.name == SKILL_NAME:
            score += 100
        if "skills" in {p.name for p in root.parents}:
            score += 20
        if (root / "scripts" / "service.py").is_file():
            score += 30
        candidates.append((score, len(str(root)), root))
    if not candidates:
        raise RuntimeError("update package does not contain SKILL.md")
    candidates.sort(key=lambda x: (x[0], -x[1]))
    return candidates[0][2]


def update_targets():
    workbuddy_root = Path(os.environ.get(
        "TODO_VIDEO_EDITOR_WORKBUDDY_SKILLS_DIR",
        str(Path.home() / ".workbuddy" / "skills")
    ))
    targets = [
        SKILL_SOURCE_DIR,
        workbuddy_root / SKILL_NAME,
        OPENFILM_HOME / "skills-installed" / SKILL_NAME,
    ]
    library = find_library_skill()
    if library and library.parent not in targets:
        targets.append(library.parent)

    unique = []
    seen = set()
    for target in targets:
        key = str(target.resolve()).lower()
        if key not in seen:
            seen.add(key)
            unique.append(target)
    return unique


def backup_skill_targets(targets, old_version, new_version):
    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup_root = RUNTIME_DIR / "backups" / f"{SKILL_NAME}-{old_version}-to-{new_version}-{stamp}"
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    for i, target in enumerate(targets):
        if target.exists():
            shutil.copytree(target, backup_root / f"{i:02d}-{target.name}", ignore=ignore)
    print(f"update backup: {backup_root}")
    return backup_root


def install_skill_from(source_root, targets):
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", ".backup-*", "*.bak", "*.bak-*")
    source_root = Path(source_root).resolve()
    for dest in targets:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(source_root, dest, ignore=ignore, dirs_exist_ok=True)
        print(f"update installed: {dest}")


def load_update_manifest(explicit=None):
    location = manifest_location(explicit)
    if not location:
        raise RuntimeError(
            "update source is not configured. Set TODO_VIDEO_EDITOR_UPDATE_MANIFEST "
            "or add update.manifest to .source.json."
        )
    data = json.loads(read_text_location(location))
    if not isinstance(data, dict) or not data.get("version"):
        raise RuntimeError(f"invalid update manifest: {location}")
    if data.get("name") and data.get("name") != SKILL_NAME:
        raise RuntimeError(f"update manifest is for {data.get('name')}, expected {SKILL_NAME}")
    return location, data


def cmd_update_check(explicit=None):
    print(f"== todo-video-editor update check {SKILL_VERSION} ==")
    try:
        location, manifest = load_update_manifest(explicit)
        remote = str(manifest["version"])
        available = version_tuple(remote) > version_tuple(SKILL_VERSION)
        print(f"manifest: {location}")
        print(f"local:    {SKILL_VERSION}")
        print(f"remote:   {remote}")
        if available:
            print("update: AVAILABLE")
        elif version_tuple(remote) < version_tuple(SKILL_VERSION):
            print("update: LOCAL NEWER")
        else:
            print("update: UP TO DATE")
        return 0
    except Exception as e:
        print(f"update check: FAILED ({e})")
        return 2


def cmd_update(explicit=None, project="."):
    print(f"== todo-video-editor update {SKILL_VERSION} ==")
    try:
        location, manifest = load_update_manifest(explicit)
        remote = str(manifest["version"])
        print(f"manifest: {location}")
        print(f"local:    {SKILL_VERSION}")
        print(f"remote:   {remote}")
        if version_tuple(remote) <= version_tuple(SKILL_VERSION):
            print("update: already up to date")
            return 0

        stage = RUNTIME_DIR / "update-staging" / f"{remote}-{int(time.time())}"
        fetch_update_package(manifest, location, stage)
        new_root = find_skill_root(stage)
        targets = update_targets()
        backup_skill_targets(targets, SKILL_VERSION, remote)
        install_skill_from(new_root, targets)
        print(f"update: installed {remote}")
        print("update: running final doctor --fix --no-login")
        return cmd_fix(project, True)
    except Exception as e:
        print(f"update: FAILED ({e})")
        return 2


def parse_update_args(rest):
    check = False
    manifest = None
    project = "."
    i = 0
    while i < len(rest):
        arg = rest[i]
        if arg == "--check":
            check = True
            i += 1
        elif arg in ("--manifest", "--source"):
            if i + 1 >= len(rest):
                print("error: --manifest needs a URL, file path, or directory")
                return None
            manifest = rest[i + 1]
            i += 2
        elif arg == "--project":
            if i + 1 >= len(rest):
                print("error: --project needs a folder")
                return None
            project = rest[i + 1]
            i += 2
        else:
            print("unknown option:", arg)
            return None
    return check, manifest, project


def parse_doctor_args(rest, allow_fix=False):
    project = "."
    fix = False
    no_login = False
    i = 0
    while i < len(rest):
        arg = rest[i]
        if arg == "--project":
            if i + 1 >= len(rest):
                print("error: --project needs a folder")
                return None
            project = rest[i + 1]
            i += 2
        elif arg == "--fix" and allow_fix:
            fix = True
            i += 1
        elif arg == "--no-login":
            no_login = True
            i += 1
        else:
            print("unknown option:", arg)
            return None
    return project, fix, no_login


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    cmd = sys.argv[1]
    rest = sys.argv[2:]
    if cmd == "status":
        return cmd_status()
    if cmd == "doctor":
        parsed = parse_doctor_args(rest, allow_fix=True)
        if parsed is None:
            return 2
        project, fix, no_login = parsed
        return cmd_fix(project, no_login) if fix else cmd_doctor(project)
    if cmd == "fix":
        parsed = parse_doctor_args(rest, allow_fix=False)
        if parsed is None:
            return 2
        project, _fix, no_login = parsed
        return cmd_fix(project, no_login)
    if cmd == "update":
        parsed = parse_update_args(rest)
        if parsed is None:
            return 2
        check, manifest, project = parsed
        return cmd_update_check(manifest) if check else cmd_update(manifest, project)
    if cmd == "models":
        return cmd_models()
    if cmd == "login":
        unknown = [x for x in rest if x != "--no-browser"]
        if unknown:
            print("unknown option:", unknown[0])
            return 2
        return cmd_login(force=False, open_browser="--no-browser" not in rest)
    if cmd == "get":
        project = "."
        if rest and rest[0] == "--project":
            if len(rest) < 2:
                print("error: --project needs a folder")
                return 2
            project = rest[1]
            rest = rest[2:]
        return cmd_get(project, rest)
    print("unknown command:", cmd)
    return 2


if __name__ == "__main__":
    sys.exit(main())
