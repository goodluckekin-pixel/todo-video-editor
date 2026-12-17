"""Best-effort, shared 24-hour reminder cache.

No background process, no package downloads, and no automatic installation.
The only remote operation is reading the configured version manifest.
"""
import hashlib
import json
import math
import os
import queue
import re
import threading
import time
from pathlib import Path

INTERVAL_SECONDS = 24 * 60 * 60
NETWORK_TIMEOUT_SECONDS = 4
DISABLE_ENV = "TODO_VIDEO_EDITOR_AUTO_UPDATE"
_VERSION_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")


def version_tuple(value):
    if not isinstance(value, str) or len(value) > 32 or not _VERSION_RE.fullmatch(value):
        raise ValueError("invalid release version")
    return tuple(int(part) for part in value.split("."))


def enabled():
    return os.environ.get(DISABLE_ENV, "1").strip().lower() not in ("0", "false", "no", "off")


def _read_state(path, source_hash):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("source_hash") == source_hash:
            return data
    except (OSError, ValueError, TypeError):
        pass
    return {"source_hash": source_hash}


def _recent(value, now):
    return (type(value) in (int, float) and math.isfinite(value)
            and 0 <= now - value < INTERVAL_SECONDS)


def _write_state(path, state):
    # Only the lock holder writes this file. Atomic replacement prevents
    # another process from seeing a half-written JSON document.
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def _try_lock(handle):
    """Nonblocking OS lock, released automatically on process exit."""
    if os.name == "nt":
        import msvcrt
        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            handle.write(b"\0")
            handle.flush()
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            return False
    else:
        import fcntl
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return False
    return True


def _bounded_load(loader, timeout):
    """Enforce a wall-clock limit even if DNS/socket resolution stalls."""
    result = queue.Queue(maxsize=1)

    def worker():
        try:
            result.put((True, loader()))
        except Exception as exc:
            result.put((False, exc))

    threading.Thread(target=worker, daemon=True).start()
    try:
        ok, payload = result.get(timeout=timeout)
    except queue.Empty:
        raise TimeoutError("update manifest check exceeded time limit") from None
    if not ok:
        raise payload
    return payload


def check_due(runtime_dir, source, local_version, loader, *, now=None,
              timeout=NETWORK_TIMEOUT_SECONDS):
    """Return a status, optionally one notification, without modifying the skill.

    The cache is shared by all copies using the same runtime directory and
    source. Attempts (including failed ones) are throttled to once per 24h.
    A notice is issued no more than once per release per 24h.
    """
    if not enabled():
        return {"status": "DISABLED"}
    if not source:
        return {"status": "NO_SOURCE"}
    try:
        local = version_tuple(local_version)
        now = time.time() if now is None else float(now)
        if not math.isfinite(now):
            return {"status": "SKIPPED"}
        directory = Path(runtime_dir)
        directory.mkdir(parents=True, exist_ok=True)
        state_path = directory / "update-check.json"
        lock_path = directory / "update-check.lock"
        source_hash = hashlib.sha256(str(source).encode("utf-8")).hexdigest()
        with lock_path.open("a+b") as lock:
            if not _try_lock(lock):
                return {"status": "BUSY"}
            state = _read_state(state_path, source_hash)
            cached = _recent(state.get("last_attempt_at"), now)
            if not cached:
                # Reserve the interval before network I/O. An interruption or
                # unavailable network must not cause every next command to retry.
                state["last_attempt_at"] = now
                state["last_status"] = "FAILED"
                state["remote_version"] = None
                _write_state(state_path, state)
                try:
                    manifest = _bounded_load(loader, timeout)
                    remote = manifest["version"]
                    version_tuple(remote)
                    if not any(isinstance(manifest.get(key), str) and manifest[key].strip()
                               for key in ("package", "archive", "url")):
                        raise ValueError("manifest has no update package")
                    state["remote_version"] = remote
                    state["last_status"] = "OK"
                    state["last_checked_at"] = now
                    _write_state(state_path, state)
                except Exception:
                    return {"status": "FAILED"}
            if state.get("last_status") != "OK":
                return {"status": "CACHED_FAILURE" if cached else "FAILED"}
            remote = state.get("remote_version")
            try:
                newer = version_tuple(remote) > local
            except ValueError:
                return {"status": "CACHED_FAILURE"}
            if not newer:
                return {"status": "CACHED" if cached else "UP_TO_DATE"}
            if (state.get("last_notified_version") == remote
                    and _recent(state.get("last_notified_at"), now)):
                return {"status": "CACHED"}
            state["last_notified_version"] = remote
            state["last_notified_at"] = now
            _write_state(state_path, state)
            return {"status": "AVAILABLE", "local": local_version, "remote": remote}
    except Exception:
        # No permission to cache, malformed state, unavailable locks, etc.
        # An optional reminder must never prevent normal project/media work.
        return {"status": "SKIPPED"}
