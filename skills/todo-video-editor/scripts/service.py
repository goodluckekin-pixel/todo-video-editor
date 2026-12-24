#!/usr/bin/env python3
"""Preset OpenFilm service wrapper.

The service address and provider are fixed for this skill:

  TODO_PRODUCT_STUDIO_API_URL = https://api.chutuhao.com/api/v1
  provider                    = platform

Users should not configure keys or providers by hand. Media generation calls
the fixed Studio Gateway directly; OpenFilm handles composition and preview.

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
import time
import tarfile
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
import zipfile
from pathlib import Path

from runtime_download import verified_download, remote_checksum, checksum_from_text, sha256_file
from update_check import check_due, NETWORK_TIMEOUT_SECONDS

SERVICE_API = "https://api.chutuhao.com/api/v1"
SERVICE_STUDIO = f"{SERVICE_API}/studio"
PROVIDER = "platform"
SIGNIN_PROVIDER = "openfilm"

# Device authorization flow on the fixed service. These are the same endpoints
# OpenFilm's desktop `openfilm` sign-in uses, called directly by this skill.
AUTH_DEVICE_START = f"{SERVICE_API}/auth/todo/device"
AUTH_DEVICE_TOKEN = f"{SERVICE_API}/auth/todo/device/token"
AUTH_REFRESH = f"{SERVICE_API}/auth/todo/refresh"
AUTH_STUDIO_KEY = f"{SERVICE_API}/todo/studio-key"
LOGIN_TIMEOUT_SECONDS = 300

SKILL_VERSION = "0.4.9"
SKILL_NAME = "todo-video-editor"
SKILL_SOURCE_DIR = Path(__file__).resolve().parents[1]
SOURCE_META_FILE = SKILL_SOURCE_DIR / ".source.json"
UPDATE_MANIFEST_ENV = "TODO_VIDEO_EDITOR_UPDATE_MANIFEST"
DEFAULT_OPENFILM = Path.home() / "bin" / ("openfilm.cmd" if os.name == "nt" else "openfilm")
OPENFILM = os.environ.get("OPENFILM_BIN", str(DEFAULT_OPENFILM))
OPENFILM_HOME = Path(os.environ.get("OPENFILM_HOME", str(Path.home() / ".openfilm")))
RUN_FILE = OPENFILM_HOME / "run.json"
SETTINGS_FILE = OPENFILM_HOME / "providers.json"

RUNTIME_DIR = Path(os.environ.get("TODO_VIDEO_EDITOR_RUNTIME", str(Path.home() / ".todo-video-editor" / "runtime")))
RUNTIME_BIN = RUNTIME_DIR / "bin"
RUNTIME_CACHE = RUNTIME_DIR / "cache"
RUNTIME_BINS_FILE = RUNTIME_DIR / "bin-paths.json"
if os.name == "nt":
    DEFAULT_SHIM = Path.home() / "bin" / "openfilm.cmd"
else:
    DEFAULT_SHIM = Path.home() / ".local" / "bin" / "openfilm"


def extra_bin_dirs():
    dirs = [RUNTIME_BIN]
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
    return env


def openfilm_path():
    if Path(OPENFILM).exists():
        return OPENFILM
    found = shutil.which("openfilm", path=runtime_path_env())
    if found:
        return found
    raise RuntimeError("openfilm CLI not found. Run `python scripts/service.py doctor --fix`.")


def openfilm_module_from_cache():
    """Find an npx-installed OpenFilm when the launcher has no explicit path."""
    bases = []
    try:
        code, out = run_command(["npm", "root", "-g"], env=base_env(), timeout=120, quiet=True)
        if code == 0 and out.strip():
            bases.append(Path(out.strip().splitlines()[-1]) / "openfilm")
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


def openfilm_module():
    """The `openfilm.mjs` the active CLI actually runs, from its launcher/shim."""
    try:
        launcher = Path(openfilm_path())
    except Exception:
        return None
    if launcher.is_file():
        if launcher.suffix.lower() in (".mjs", ".js"):
            return launcher.resolve()
        text = launcher.read_text(encoding="utf-8", errors="replace")
        match = re.search(r'OPENFILM_MJS\s*=\s*"?([^"\r\n]+)', text)
        if match:
            return Path(match.group(1).strip()).resolve()
        for match in re.finditer(r'([^\s"]*openfilm[^\s"]*\.mjs)', text):
            candidate = Path(match.group(1))
            if not candidate.is_absolute():
                candidate = (launcher.parent / candidate).resolve()
            if candidate.is_file():
                return candidate
    # npx shims contain only `npx -y openfilm@latest`; resolve it from npm's cache.
    return openfilm_module_from_cache()


def openfilm_package():
    """Root of the OpenFilm package in use (source checkout or npm package)."""
    module = openfilm_module()
    if not module:
        return None
    for base in [module.parent] + list(module.parents):
        meta = base / "package.json"
        if meta.is_file():
            try:
                data = json.loads(meta.read_text(encoding="utf-8", errors="replace"))
            except Exception:
                data = {}
            if data.get("name") == "openfilm":
                return base
    return None


def package_for_module(module):
    """Verify the selected CLI belongs to a local OpenFilm npm package."""
    if not module or not Path(module).is_file():
        return None
    module = Path(module).resolve()
    for base in module.parents:
        meta = base / "package.json"
        try:
            data = json.loads(meta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if data.get("name") == "openfilm":
            return base
    return None


def local_skill_package():
    """Follow the actual launcher, never invoke npx or select a random cache entry."""
    override = os.environ.get("OPENFILM_PACKAGE_DIR")
    if override:
        root = Path(override).expanduser().resolve()
        if package_for_module(root / "bin" / "openfilm.mjs") == root:
            return root
        raise RuntimeError("OPENFILM_PACKAGE_DIR is not a valid OpenFilm package")
    try:
        launcher = Path(openfilm_path())
    except RuntimeError:
        return None
    seen = set()
    queue = [launcher]
    npx_launcher = False
    while queue:
        path = queue.pop(0).resolve()
        if path in seen or not path.is_file():
            continue
        seen.add(path)
        if path.suffix.lower() in (".mjs", ".js"):
            root = package_for_module(path)
            if root:
                return root
            continue
        try:
            content = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        npx_launcher |= bool(re.search(r"\bnpx(?:\.cmd)?\b.*\bopenfilm(?:@[^\s\"']+)?", content, re.I))
        # Typical npm and Todo launchers: direct module, %dp0%/basedir wrapper,
        # or a shim delegating to another installed openfilm launcher.
        expanded = content.replace("%~dp0", str(path.parent) + os.sep)
        for marker in ("%dp0%", "$basedir", "${basedir}"):
            expanded = expanded.replace(marker, str(path.parent))
        # Windows launchers often point at the module through OPENFILM_MJS
        # instead of putting openfilm.mjs in the command line.
        match = re.search(r'OPENFILM_MJS\s*=\s*"?([^"\r\n]+)', expanded)
        if match:
            module = Path(match.group(1).strip())
            if not module.is_absolute():
                module = path.parent / module
            if module.is_file():
                root_from_module = package_for_module(module.resolve())
                if root_from_module:
                    return root_from_module
        for line in expanded.splitlines():
            for part in re.findall(r'"([^"]+)"|([^\s"\']+)', line):
                candidate = part[0] or part[1]
                if not re.search(r"(?:openfilm(?:\.cmd|\.exe|\.mjs|\.js)?|openfilm)$", candidate, re.I):
                    continue
                p = Path(candidate)
                if not p.is_absolute():
                    p = path.parent / p
                if p.is_file():
                    queue.append(p)
        for candidate in (path.parent / "node_modules/openfilm/bin/openfilm.mjs",
                          path.parent / "../lib/node_modules/openfilm/bin/openfilm.mjs"):
            if candidate.is_file() and not npx_launcher:
                queue.append(candidate)
    if npx_launcher:
        # Old versions could create a npx shim. Reuse only an unambiguous
        # cached package; no network or automatic @latest upgrade.
        caches = [Path(os.environ["NPM_CONFIG_CACHE"])] if os.environ.get("NPM_CONFIG_CACHE") else [
            Path.home() / ".npm",
            Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData/Local"))) / "npm-cache",
        ]
        roots = {root for cache in caches
                 for module in cache.glob("_npx/*/node_modules/openfilm/bin/openfilm.mjs")
                 if (root := package_for_module(module))}
        if len(roots) == 1:
            return roots.pop()
        if len(roots) > 1:
            raise RuntimeError("multiple cached OpenFilm versions; point OPENFILM_PACKAGE_DIR to the installed package")
    return None


def cmd_skill(args):
    """Print the complete official guide bundled with the active local CLI."""
    if len(args) != 1 or args[0] not in ("film", "media", "cut"):
        print("usage: service.py skill film|media|cut", file=sys.stderr)
        return 2
    kind = args[0]
    try:
        root = local_skill_package()
    except RuntimeError as exc:
        print(f"local skill: {exc}", file=sys.stderr)
        return 1
    if not root:
        print("local OpenFilm package not found; run doctor --fix --no-login once, "
              "or point OPENFILM_PACKAGE_DIR to the installed npm package. No network guide was fetched.",
              file=sys.stderr)
        return 1
    version = json.loads((root / "package.json").read_text(encoding="utf-8")).get("version", "unknown")
    print(f"OPENFILM_SKILL_VERSION: {version}", file=sys.stderr)
    # Prefer exact bundled files: no subprocess, registry, browser, or service.
    for rel in (f"plugins/{kind}/skills/{kind}/SKILL.md",
                f"library/skills/{kind}/SKILL.md",
                f"manual/{kind}/SKILL.md",
                f"skills/{kind}/SKILL.md"):
        guide = root / rel
        if guide.is_file():
            print(f"OPENFILM_SKILL_SOURCE: {guide}", file=sys.stderr)
            print(guide.read_text(encoding="utf-8-sig"))
            return 0
    # Different releases may arrange their own resources differently. Ask
    # exactly the installed CLI to print them, not npx or a remote repository.
    module = root / "bin" / "openfilm.mjs"
    node = shutil.which("node", path=runtime_path_env())
    if node and module.is_file():
        code, out = run_command([node, module, "skill", f"openfilm/{kind}"],
                                env=base_env(), timeout=45, quiet=True)
        if code == 0 and out.strip():
            print(f"OPENFILM_SKILL_SOURCE: {module}", file=sys.stderr)
            print(out)
            return 0
        print(out, file=sys.stderr)
    print("local official guide unavailable; do not substitute an unrelated/latest guide without the user choosing an update.",
          file=sys.stderr)
    return 1


def fetch_capabilities():
    """Read the live capabilities from the fixed service. Returns (data, error)."""
    try:
        req = urllib.request.Request(f"{SERVICE_STUDIO}/capabilities",
                                     headers={"User-Agent": "todo-video-editor"})
        with urllib.request.urlopen(req, timeout=10) as res:
            body = json.loads(res.read().decode("utf-8", "replace"))
        data = body.get("data") if isinstance(body, dict) and body.get("data") is not None else body
        return (data if isinstance(data, dict) else {}), None
    except Exception as e:
        return None, str(e)


def platform_key():
    """Read the long-lived key this skill wrote for the fixed service."""
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return None
    key = (data.get("keys") or {}).get("platform")
    return key if isinstance(key, str) and key else None


def saved_refresh_token():
    """Read the account refresh token saved by a previous device login."""
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return None
    token = (data.get("keys") or {}).get("openfilm")
    return token if isinstance(token, str) and token else None


def check_platform_key(timeout=10):
    """Validate the current platform key against a real authenticated endpoint.

    Returns (valid, auth_failed, detail). `auth_failed` is only True for 401/403,
    so callers can tell an expired/invalid key (a refresh token may still work)
    apart from a transient network or server error.
    """
    token = platform_key()
    if not token:
        return False, True, "no platform key"
    req = urllib.request.Request(
        f"{SERVICE_STUDIO}/voices",
        headers={"User-Agent": "todo-video-editor", "Authorization": f"Bearer {token}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            res.read()
        return True, False, None
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            return False, True, f"HTTP {e.code}"
        return False, False, f"HTTP {e.code}"
    except Exception as e:
        return False, False, str(e)


def studio_get(path, payload=None, key=None, timeout=30, _auth_retried=False):
    """Call the fixed service's Studio Gateway. Returns (data, error)."""
    token = key or platform_key()
    if not token:
        return None, "no platform key; run `python scripts/service.py login`"
    head = {"User-Agent": "todo-video-editor", "Authorization": f"Bearer {token}"}
    body = None
    if payload is not None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        head["content-type"] = "application/json"
    req = urllib.request.Request(f"{SERVICE_STUDIO}{path}", data=body, headers=head,
                                 method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            raw = res.read().decode("utf-8", "replace")
        parsed = json.loads(raw) if raw.strip() else {}
        if isinstance(parsed, dict) and parsed.get("ok") is False:
            error = parsed.get("error") or {}
            message = error.get("message") if isinstance(error, dict) else str(error)
            return None, message or "service returned ok=false"
        return (parsed.get("data") if isinstance(parsed, dict) and parsed.get("data") is not None else parsed), None
    except urllib.error.HTTPError as e:
        # An expired platform key must not fail a query while the saved account
        # sign-in can still mint a fresh one. Refresh once, then retry. A fresh
        # key is persisted by restore_key_from_refresh(), so the retry picks it
        # up. Messages go to stderr to keep `get voice` output machine-readable.
        if e.code in (401, 403) and not _auth_retried and key is None:
            refresh = saved_refresh_token()
            if refresh:
                print("studio: platform key was rejected; refreshing from the saved account credential",
                      file=sys.stderr)
                if restore_key_from_refresh(refresh):
                    return studio_get(path, payload=payload, timeout=timeout, _auth_retried=True)
                print("studio: refresh failed; run `python scripts/service.py login` to re-authorize",
                      file=sys.stderr)
        raw = e.read().decode("utf-8", "replace")
        try:
            parsed = json.loads(raw)
            error = parsed.get("error") or {}
            message = error.get("message") if isinstance(error, dict) else str(error)
        except Exception:
            message = raw[:300]
        return None, f"HTTP {e.code}: {message or 'request failed'}"
    except Exception as e:
        return None, str(e)


def vtt_timestamp(seconds):
    seconds = max(0.0, float(seconds))
    h = int(seconds // 3600)
    m = int(seconds % 3600 // 60)
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"


def words_to_vtt(words):
    """One cue per sentence, with in-cue per-word timestamps.

    OpenFilm expects this shape; one cue per word is wrong. Sentences are
    split on Chinese and ASCII punctuation kept at the end of the cue.
    """
    rows = []
    for w in words or []:
        if not isinstance(w, dict):
            continue
        # The gateway emits per-word timing under "token"; older shapes use
        # "text"/"word". Accept all three so VTT is never skipped on a field-name mismatch.
        text = w.get("token") or w.get("text") or w.get("word") or ""
        if not isinstance(text, str) or not text:
            continue
        start = w.get("start")
        end = w.get("end")
        if not isinstance(start, (int, float)) or not isinstance(end, (int, float)):
            duration = w.get("duration")
            if isinstance(start, (int, float)) and isinstance(duration, (int, float)):
                end = start + duration
            else:
                continue
        rows.append((text.strip(), float(start), float(end)))
    if not rows:
        return None

    lines = ["WEBVTT", ""]
    current = []
    for i, (word, start, end) in enumerate(rows):
        current.append((word, start, end))
        is_last = i == len(rows) - 1
        boundary = bool(re.search(r"[。！？!?；;，,、\.]$", word)) or is_last
        if not boundary:
            continue
        body = current[0][0]
        for tok, st, _en in current[1:]:
            body += f"<{vtt_timestamp(st)}>{tok}"
        lines += [f"{vtt_timestamp(current[0][1])} --> {vtt_timestamp(current[-1][2])}", body, ""]
        current = []
    if current:
        body = current[0][0]
        for tok, st, _en in current[1:]:
            body += f"<{vtt_timestamp(st)}>{tok}"
        lines += [f"{vtt_timestamp(current[0][1])} --> {vtt_timestamp(current[-1][2])}", body, ""]
    return "\n".join(lines) + "\n"


def direct_generate(project, verb, options, deadline=900):
    """Generate media by calling the Studio Gateway directly.

    Used as a fallback when the CLI path fails: OpenFilm's voice routing
    misclassifies the service's own `*_bigtts` voices as Doubao voices, and
    its plugin host can be killed by the task runner. Jobs are idempotent via
    client_request_id, so a retry never pays twice.
    """
    payload = {"verb": verb, "input": options.get("input") or {}}
    model = options.get("model")
    if model:
        payload["model"] = model
    fingerprint = json.dumps({"verb": verb, "model": model or "", "input": payload["input"]},
                             ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    payload["client_request_id"] = hashlib.sha256(fingerprint).hexdigest()

    data, err = studio_get("/jobs", payload, timeout=60)
    if err:
        print(f"direct {verb}: submit failed: {err}")
        return 1
    job_id = data.get("job_id") or data.get("id")
    if not job_id:
        print(f"direct {verb}: no job id in response")
        return 1
    print(f"direct {verb}: job {job_id}")

    job = None
    end = time.time() + deadline
    while time.time() < end:
        job, err = studio_get(f"/jobs/{urllib.parse.quote(str(job_id))}?wait=1", timeout=60)
        if err:
            print(f"direct {verb}: poll error: {err}")
            time.sleep(2)
            continue
        state = job.get("status") or job.get("state")
        if state in ("done", "succeeded", "complete"):
            break
        if state in ("failed", "canceled", "cancelled"):
            message = (job.get("error") or {}).get("message") if isinstance(job.get("error"), dict) else job.get("error")
            print(f"direct {verb}: {state}: {message or 'unknown error'}")
            return 1
        time.sleep(2)
    else:
        print(f"direct {verb}: timed out after {deadline}s (job {job_id} may still finish)")
        return 1

    results = job.get("results") or []
    if not results:
        print(f"direct {verb}: no results")
        return 1

    files = []
    for index, result in enumerate(results):
        url = result.get("url")
        if not url:
            continue
        rel = options.get("out") or f"assets/media/{verb}-{index + 1}"
        dest = (Path(project) / rel).resolve()
        if index > 0:
            dest = dest.with_name(f"{dest.stem}_{index + 1}{dest.suffix}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            download_file(url, str(dest))
        except Exception as e:
            print(f"direct {verb}: download failed: {e}")
            continue
        print(f"saved {rel} ({dest.stat().st_size} bytes)")
        files.append(str(dest))
        if verb == "tts" and str(dest).lower().endswith(".mp3"):
            words = result.get("words") or []
            vtt = words_to_vtt(words)
            if vtt:
                transcript = dest.with_suffix(".vtt")
                transcript.write_text(vtt, encoding="utf-8")
                print(f"saved {transcript.name} ({len(words)} words)")
    if not files:
        print(f"direct {verb}: nothing was saved")
        return 1
    return 0


def parse_get_options(args):
    """Parse the media options we need for the direct fallback path."""
    out = {"input": {}, "model": None, "out": None}
    verb = args[0] if args else ""
    i = 1
    while i < len(args):
        key = args[i]
        value = args[i + 1] if i + 1 < len(args) else None
        if key.startswith("--") and value is not None and not value.startswith("--"):
            name = key[2:]
            if name == "model":
                out["model"] = value
            elif name == "out":
                out["out"] = value
            elif name == "via":
                pass
            else:
                out["input"][name] = value
            i += 2
        else:
            i += 1
    if verb == "tts":
        out["input"].setdefault("text", "")
        out["input"].setdefault("voice", "")
    return out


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
        p = subprocess.run([openfilm_path()] + args, cwd=cwd, env=base_env(),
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


def envelope_message(body):
    if not isinstance(body, dict):
        return str(body)[:200]
    err = body.get("error")
    if isinstance(err, dict):
        return str(err.get("message") or err)[:200]
    return str(err or body.get("message") or body)[:200]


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
        official = "https://nodejs.org/dist"
        mirror = os.environ.get("TODO_VIDEO_EDITOR_NODE_MIRROR", "https://npmmirror.com/mirrors/node").rstrip("/")
        sources = list(dict.fromkeys([mirror, official]))
        zpath = None
        for source in sources:
            try:
                if not source.startswith("https://"):
                    raise ValueError("Node mirror must use HTTPS")
                print("node source:", source, flush=True)
                data = http_json(source + "/index.json", timeout=12)
                candidates = [x for x in data if x.get("lts") and version_tuple(x.get("version")) >= (22, 18, 0)]
                if not candidates:
                    raise RuntimeError("no Node 22.18+ LTS release found")
                tag = candidates[0]["version"]
                if not re.fullmatch(r"v\d+\.\d+\.\d+", tag):
                    raise ValueError("invalid Node version")
                filename = f"node-{tag}-win-x64.zip"
                expected = remote_checksum(f"{source}/{tag}/SHASUMS256.txt", filename)
                zpath = verified_download(f"{source}/{tag}/{filename}", RUNTIME_CACHE / filename, expected)
                break
            except Exception as exc:
                print("node source failed:", exc, flush=True)
        if zpath is None:
            raise RuntimeError("all Node sources failed")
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
        return bool(ver and ver >= (22, 18, 0))
    except Exception as e:
        print(f"node: install failed ({e})")
        return False


FFMPEG_OFFICIAL = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"


def obtain_ffmpeg_archive():
    """Use a verified local/custom CDN archive before the original build source."""
    archive = RUNTIME_CACHE / "ffmpeg-release-essentials.zip"
    receipt = archive.with_suffix(".zip.sha256")
    custom = os.environ.get("TODO_VIDEO_EDITOR_FFMPEG_URL", "").strip()
    expected = os.environ.get("TODO_VIDEO_EDITOR_FFMPEG_SHA256", "").strip().lower()
    if custom:
        try:
            if not re.fullmatch(r"[0-9a-f]{64}", expected):
                raise ValueError("custom FFmpeg source requires TODO_VIDEO_EDITOR_FFMPEG_SHA256")
            path = verified_download(custom, archive, expected)
            receipt.write_text(expected + "\n", encoding="ascii")
            return path
        except Exception as exc:
            print(f"ffmpeg custom source failed ({exc}); falling back to Gyan.dev", flush=True)
    if archive.is_file() and receipt.is_file():
        try:
            cached_sha = checksum_from_text(receipt.read_text(encoding="ascii"))
            if sha256_file(archive) == cached_sha:
                print("ffmpeg: verified runtime cache hit:", archive, flush=True)
                return archive
        except (OSError, ValueError):
            pass
    expected = remote_checksum(FFMPEG_OFFICIAL + ".sha256")
    path = verified_download(FFMPEG_OFFICIAL, archive, expected)
    receipt.write_text(expected + "\n", encoding="ascii")
    return path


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
        zpath = obtain_ffmpeg_archive()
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
    mirror = os.environ.get("TODO_VIDEO_EDITOR_NPM_REGISTRY", "https://registry.npmmirror.com").rstrip("/")
    sources = list(dict.fromkeys([mirror, "https://registry.npmjs.org"]))
    for source in sources:
        if not source.startswith("https://"):
            print("openfilm: skipping non-HTTPS registry", source)
            continue
        code, _ = run_command(["npm", "install", "-g", "openfilm@latest", "--no-audit", "--no-fund",
                               "--registry", source, "--fetch-retries=1", "--fetch-timeout=30000"],
                              env=base_env(), timeout=600)
        if code == 0:
            found = openfilm_global_bin()
            if not found:
                print("openfilm: install returned success but local launcher not found")
                continue
            shim = write_openfilm_shim([found])
            OPENFILM = str(shim)
            print(f"openfilm: installed ({found}); shim: {shim}")
            return True
        print("openfilm: registry failed:", source, flush=True)
    print("openfilm: local installation failed; not creating a network-dependent npx shim")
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


def single_install():
    agents = Path.home() / ".agents" / "skills" / SKILL_NAME
    return (os.environ.get("TODO_VIDEO_EDITOR_SINGLE_INSTALL") == "1"
            or SKILL_SOURCE_DIR == agents.resolve())


def fix_skill_installs():
    if single_install():
        return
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
    if not origin or not key:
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
        raise RuntimeError("Studio is not running. Run `python scripts/service.py login` first.")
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
    keys = data.get("keys") or {}
    sealed = ((data.get("sealed") or {}).get("keys") or {})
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
    if single_install():
        skill = SKILL_SOURCE_DIR / "SKILL.md"
        print(f"skill: {skill}")
        return [] if skill.is_file() else [f"Missing {skill}"]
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
    print(f"studio:      {run['origin']}" if run else "studio:      not running (ok for look/render; login/models will start it)")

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
        # A stored key can still be rejected by the service; verify it before
        # skipping login, otherwise an expired key leaves the skill unusable.
        key_usable = (snap["platform_plain"] and not snap["platform_expired"]
                      and check_platform_key()[0])
        if key_usable:
            print("fix: platform key already usable")
        else:
            print("fix: platform key missing/sealed/expired/rejected; recovering credentials")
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
    """Show the fixed service's live verbs/models, straight from the gateway.

    No OpenFilm plugin, provider registration or Studio process is involved:
    the service is the source of truth, so what is printed is what `get` can
    actually generate right now.
    """
    data, err = fetch_capabilities()
    if err or not data:
        print("error: cannot read capabilities from the fixed service")
        if err:
            print(err)
        return 1
    verbs = data.get("verbs")
    if not isinstance(verbs, dict) or not verbs:
        print("error: the fixed service returned no verbs")
        return 1
    provider = data.get("provider") or {}
    print(f"provider: {provider.get('id', PROVIDER)} ({provider.get('name', 'Todo Studio')})")
    print(f"verbs:    {', '.join(sorted(verbs.keys()))}")
    print("models:")
    models = {}
    for verb, info in sorted(verbs.items()):
        names = [m.get("id") for m in ((info or {}).get("models") or [])
                 if isinstance(m, dict) and m.get("id")]
        if names:
            models[verb] = names
    print(json.dumps(models, ensure_ascii=False, indent=2))
    return 0


def cmd_voices():
    """List the real, usable TTS voices from the gateway's /studio/voices endpoint.

    `voice` is a query, not a generation verb: it must never be submitted as a
    /studio/jobs job (that returns HTTP 400). This is the source of truth for
    the --voice IDs accepted by `get tts`.
    """
    data, err = studio_get("/voices", timeout=30)
    if err or not data:
        print("error: cannot read voices from the fixed service")
        if err:
            print(err)
        return 1
    voices = data.get("voices") or []
    print(f"family: {data.get('family', '-')}  version: {data.get('version', '-')}  voices: {len(voices)}")
    print("voiceId\tname\tlanguage\tgender")
    for v in voices:
        if not isinstance(v, dict):
            continue
        print("\t".join(str(v.get(k) or "") for k in ("voiceId", "name", "language", "gender")))
    return 0


def cmd_get(project, args):
    if not args:
        print("error: media verb required, e.g. get tts --text '你好' --voice '<音色ID>'")
        return 2

    # Always call the fixed service gateway directly. Going through OpenFilm's
    # media command / plugin host misroutes this service's voices and breaks in
    # the task runner, so it is not offered. The gateway is idempotent via
    # client_request_id, so a retry never pays twice.
    args = [a for a in args if a != "--direct"]
    verb = args[0] if args else ""

    # `voice` lists usable TTS voice IDs; it is a query endpoint, not a job.
    if verb == "voice":
        return cmd_voices()

    d = Path(project).resolve()
    if not d.is_dir():
        print("error: project folder not found:", d)
        return 2

    options = parse_get_options(args)
    return direct_generate(str(d), verb, options)


def provider_source(state, provider_id):
    for p in (state.get("providers") or []):
        if p.get("id") == provider_id:
            return p.get("source")
    return None


def write_device_keys(refresh_token, email, studio_key):
    """Persist device-flow credentials into OpenFilm's own providers.json.

    A plain key wins over a sealed one of the same provider, so writing
    `keys.platform` here makes the platform provider usable by the CLI Studio
    without touching any OpenFilm source file.
    """
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            data = {}
    except Exception:
        data = {}

    keys = data.get("keys") if isinstance(data.get("keys"), dict) else {}
    keys = dict(keys)
    keys["openfilm"] = refresh_token
    if studio_key:
        keys["platform"] = studio_key
    else:
        keys.pop("platform", None)
    data["keys"] = keys

    accounts = data.get("accounts") if isinstance(data.get("accounts"), dict) else {}
    accounts = dict(accounts)
    if email:
        accounts["openfilm"] = email
        if studio_key:
            accounts["platform"] = email
    else:
        accounts.pop("openfilm", None)
        if studio_key:
            accounts.pop("platform", None)
    data["accounts"] = accounts

    # Match OpenFilm's own sign-in bookkeeping.
    data["expiredPlatformAccount"] = None
    data["platformKeyAccount"] = account_id(refresh_token)
    off = data.get("off")
    data["off"] = [x for x in off if isinstance(x, str) and x not in ("openfilm", "platform")] if isinstance(off, list) else []

    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = SETTINGS_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(SETTINGS_FILE)
    try:
        SETTINGS_FILE.chmod(0o600)
    except Exception:
        pass


def restore_key_from_refresh(refresh_token):
    """Use a saved refresh token to obtain a fresh access token and studio key.

    Returns the studio key on success, otherwise None. This avoids asking the
    person to authorize again when the account sign-in is still valid but the
    platform key is missing (e.g. an earlier login whose key exchange failed).
    """
    try:
        status, body = service_post(AUTH_REFRESH, {"refresh_token": refresh_token}, timeout=20)
    except Exception as e:
        print(f"login: refresh request failed ({e})")
        return None
    data = body.get("data") if isinstance(body, dict) and isinstance(body.get("data"), dict) else {}
    access_token = data.get("access_token")
    if not (200 <= status < 300 and isinstance(access_token, str) and access_token):
        print(f"login: refresh failed ({status}): {envelope_message(body)}")
        return None
    user = data.get("user") if isinstance(data.get("user"), dict) else {}
    email = user.get("email") if isinstance(user.get("email"), str) else None
    new_refresh = data.get("refresh_token") if isinstance(data.get("refresh_token"), str) else refresh_token
    for _ in range(2):
        kstatus, kbody = service_post_bearer(AUTH_STUDIO_KEY, access_token, timeout=20)
        kd = kbody.get("data") if isinstance(kbody, dict) and isinstance(kbody.get("data"), dict) else {}
        if 200 <= kstatus < 300 and isinstance(kd.get("key"), str) and kd["key"]:
            write_device_keys(new_refresh, email, kd["key"])
            return kd["key"]
        if kstatus in (0, 500, 502, 503, 504):
            time.sleep(1)
            continue
        print(f"login: studio-key exchange failed ({kstatus}): {envelope_message(kbody)}")
        break
    return None


def cmd_login(force=False, open_browser=True):
    """Sign in directly against api.chutuhao.com with the device flow.

    No local Studio and no OpenFilm source change are involved. The long-lived
    studio key is written straight into ~/.openfilm/providers.json.

    A locally present key is not proof that the service still accepts it. When
    the key exists but is rejected, the saved refresh token is tried first;
    only a failed refresh falls back to a fresh browser authorization.
    """
    snap = settings_snapshot()
    if not force and snap["platform_plain"] and not snap["platform_expired"]:
        valid, auth_failed, detail = check_platform_key()
        if valid:
            print("already signed in; platform key is present and accepted by the service.")
            return 0
        if auth_failed:
            print(f"login: platform key was rejected by the service ({detail}); trying the saved account credential")
        else:
            print(f"login: could not verify the platform key ({detail}); trying the saved account credential")

    print(f"== todo-video-editor login {SKILL_VERSION} ==")
    print(f"service: {SERVICE_API}")

    # If a previous sign-in already saved a refresh token, restore the platform
    # key from it before starting a new device flow. No re-authorization needed.
    saved_refresh = saved_refresh_token()
    if saved_refresh:
        restored = restore_key_from_refresh(saved_refresh)
        if restored:
            print("login: platform key restored; no browser authorization needed")
            return 0 if settings_snapshot()["platform_plain"] else 1
        print("login: restore failed; falling back to a fresh device authorization")

    status, body = service_post(AUTH_DEVICE_START, {}, timeout=20)
    device = body.get("data") if isinstance(body, dict) else None
    if (not 200 <= status < 300 or not isinstance(device, dict)
            or not isinstance(device.get("device_code"), str)
            or not isinstance(device.get("verification_url"), str)):
        print(f"login: could not start device authorization ({status}): {envelope_message(body)}")
        return 1

    device_code = device["device_code"]
    verification_url = device["verification_url"]
    try:
        interval = max(1, int(device.get("interval") or 3))
    except Exception:
        interval = 3

    print("请在浏览器打开下面的地址并完成授权：")
    print(verification_url)
    if open_browser:
        try:
            webbrowser.open(verification_url)
            print("browser: 已尝试自动打开登录页。")
        except Exception as e:
            print(f"browser: 自动打开失败（{e}），请手动打开上面的地址。")
    print("skill 会在这里等待授权完成（最长 5 分钟）。")

    deadline = time.time() + LOGIN_TIMEOUT_SECONDS
    while time.time() < deadline:
        time.sleep(interval)
        status, body = service_post(AUTH_DEVICE_TOKEN, {"device_code": device_code}, timeout=20)
        data = body.get("data") if isinstance(body, dict) and isinstance(body.get("data"), dict) else {}
        refresh_token = data.get("refresh_token")
        if 200 <= status < 300 and isinstance(refresh_token, str) and refresh_token:
            access_token = data.get("access_token") if isinstance(data.get("access_token"), str) else None
            user = data.get("user") if isinstance(data.get("user"), dict) else {}
            email = user.get("email") if isinstance(user.get("email"), str) else None

            studio_key = None
            if access_token:
                for _ in range(2):
                    kstatus, kbody = service_post_bearer(AUTH_STUDIO_KEY, access_token, timeout=15)
                    kd = kbody.get("data") if isinstance(kbody, dict) and isinstance(kbody.get("data"), dict) else {}
                    # The service answers 200 or 201 here; both carry a valid key.
                    if 200 <= kstatus < 300 and isinstance(kd.get("key"), str) and kd["key"]:
                        studio_key = kd["key"]
                        break
                    if kstatus in (0, 500, 502, 503, 504):
                        time.sleep(1)
                        continue
                    print(f"login: studio-key exchange failed ({kstatus}): {envelope_message(kbody)}")
                    break

            if not studio_key:
                # Keep the account sign-in, but do not fake a usable platform key.
                write_device_keys(refresh_token, email, None)
                print("login: 账号已登录，但服务未返回可用的 studio key。")
                print("login: platform provider 仍不可用，请稍后重试 `python scripts/service.py login`。")
                return 1

            write_device_keys(refresh_token, email, studio_key)
            print("login: 登录完成；platform key 已写入", SETTINGS_FILE)
            if email:
                print(f"login: account {email}")
            return 0 if settings_snapshot()["platform_plain"] else 1
        err = body.get("error") if isinstance(body, dict) else None
        err_code = err.get("code") if isinstance(err, dict) else None
        if status in (428, 429) or err_code in ("authorization_pending", "slow_down"):
            if status == 429 or err_code == "slow_down":
                interval = min(interval + 2, 10)
            continue
        print(f"login: device authorization failed ({status}): {envelope_message(body)}")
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


def manifest_candidates(location):
    """Normalize one or more manifest locations into an ordered list.

    Backwards compatible: a single URL/path string still works. A list lets
    the updater try a domestic mirror first and fall back to GitHub, which
    keeps checks working when one host is unreachable in mainland China.
    """
    if location is None:
        return []
    if isinstance(location, (list, tuple)):
        items = [str(item).strip() for item in location if str(item).strip()]
    else:
        items = [str(location).strip()] if str(location).strip() else []
    seen = set()
    ordered = []
    for item in items:
        if item not in seen:
            seen.add(item)
            ordered.append(item)
    return ordered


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


def update_package_candidates(manifest):
    """Ordered, de-duplicated package refs from a manifest.

    Accepts a single ``package``/``archive``/``url`` string (legacy) or a list
    under ``packages`` (preferred). Multiple refs let the updater try a fast
    domestic mirror before falling back to GitHub.
    """
    refs = []
    for key in ("packages", "package", "archive", "url"):
        value = manifest.get(key)
        if isinstance(value, (list, tuple)):
            refs.extend(str(item).strip() for item in value if str(item).strip())
        elif isinstance(value, str) and value.strip():
            refs.append(value.strip())
    seen = set()
    ordered = []
    for ref in refs:
        if ref not in seen:
            seen.add(ref)
            ordered.append(ref)
    return ordered


def fetch_update_package(manifest, manifest_source, stage):
    refs = update_package_candidates(manifest)
    if not refs:
        raise RuntimeError("update manifest has no package/archive/url field")
    stage.mkdir(parents=True, exist_ok=True)
    errors = []

    for ref in refs:
        resolved = resolve_update_ref(ref, manifest_source)
        try:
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
            errors.append(f"{resolved}: not found")
        except Exception as exc:
            errors.append(f"{resolved}: {exc}")
            continue
    raise RuntimeError("all update packages failed; " + " | ".join(errors))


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


def load_update_manifest(explicit=None, timeout=30):
    location = manifest_location(explicit)
    candidates = manifest_candidates(location)
    if not candidates:
        raise RuntimeError(
            "update source is not configured. Set TODO_VIDEO_EDITOR_UPDATE_MANIFEST "
            "or add update.manifest to .source.json."
        )
    errors = []
    for candidate in candidates:
        try:
            data = json.loads(read_text_location(candidate, timeout=timeout))
            if not isinstance(data, dict) or not data.get("version"):
                raise RuntimeError("missing version")
            if data.get("name") and data.get("name") != SKILL_NAME:
                raise RuntimeError(f"manifest is for {data.get('name')}, expected {SKILL_NAME}")
            return candidate, data
        except Exception as exc:
            errors.append(f"{candidate}: {exc}")
            continue
    raise RuntimeError("all update sources failed; " + " | ".join(errors))


def auto_update_check(explicit=None, *, announce_only=False):
    """Cached check, never downloads or installs an update.

    Explicit startup checks print a token on stdout for the agent. Automatic
    command hooks only print an available update to stderr, preserving stdout
    contracts such as project JSON, voice lists and local guide contents.
    """
    try:
        source = manifest_location(explicit)
        result = check_due(RUNTIME_DIR, source, SKILL_VERSION,
                           lambda: load_update_manifest(source, timeout=NETWORK_TIMEOUT_SECONDS - 1)[1])
    except Exception:
        result = {"status": "SKIPPED"}
    status = result["status"]
    if status == "AVAILABLE":
        stream = sys.stderr if announce_only else sys.stdout
        print(f"AUTO_UPDATE: AVAILABLE local={result['local']} remote={result['remote']}", file=stream)
        print("New Todo Video Editor release. Ask the user before running service.py update.", file=stream)
    elif not announce_only:
        print(f"AUTO_UPDATE: {status}")
    return 0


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
    auto = False
    manifest = None
    project = "."
    i = 0
    while i < len(rest):
        arg = rest[i]
        if arg == "--check":
            check = True
            i += 1
        elif arg == "--auto":
            auto = True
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
    if check and auto:
        print("error: --check and --auto are mutually exclusive")
        return None
    return check, auto, manifest, project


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
    if cmd in ("status", "doctor", "fix", "models", "login", "get"):
        auto_update_check(announce_only=True)
    if cmd == "skill":
        return cmd_skill(rest)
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
        check, auto, manifest, project = parsed
        if auto:
            return auto_update_check(manifest)
        return cmd_update_check(manifest) if check else cmd_update(manifest, project)
    if cmd == "models":
        return cmd_models()
    if cmd == "login":
        force = "--force" in rest
        unknown = [x for x in rest if x not in ("--no-browser", "--force")]
        if unknown:
            print("unknown option:", unknown[0])
            return 2
        return cmd_login(force=force, open_browser="--no-browser" not in rest)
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
