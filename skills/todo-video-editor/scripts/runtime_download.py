"""Verified local runtime archive downloads; no changes to global npm settings."""
import hashlib
import re
import time
import urllib.request
from pathlib import Path


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def checksum_from_text(text, filename=None):
    for line in text.splitlines():
        match = re.match(r"^\s*([0-9a-fA-F]{64})(?:\s+\*?(.+?))?\s*$", line)
        if match and (not filename or match.group(2) == filename or not match.group(2)):
            return match.group(1).lower()
    raise ValueError("no matching SHA256 in checksum response")


def remote_checksum(url, filename=None):
    request = urllib.request.Request(url, headers={"User-Agent": "todo-video-editor"})
    with urllib.request.urlopen(request, timeout=12) as response:
        return checksum_from_text(response.read(2 * 1024 * 1024).decode("utf-8"), filename)


def verified_download(source, dest, expected, *, deadline=600):
    """Reuse a matching archive, or download/copy and verify before publishing it."""
    dest = Path(dest)
    expected = expected.lower().strip()
    if not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise ValueError("a valid SHA256 is required")
    if dest.is_file() and sha256_file(dest) == expected:
        print("runtime cache hit:", dest)
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    start = time.monotonic()
    last_progress = start
    total = 0
    local = Path(str(source))
    if str(source).startswith("https://"):
        print("runtime download:", source, flush=True)
        request = urllib.request.Request(str(source), headers={"User-Agent": "todo-video-editor"})
        stream = urllib.request.urlopen(request, timeout=20)
        length = stream.headers.get("Content-Length")
    elif local.is_file():
        print("runtime local archive:", local)
        stream = local.open("rb")
        length = local.stat().st_size
    else:
        raise ValueError("runtime source must be an HTTPS URL or existing archive path")
    with stream, part.open("wb") as output:
        while True:
            chunk = stream.read(256 * 1024)
            if not chunk:
                break
            output.write(chunk)
            total += len(chunk)
            now = time.monotonic()
            if now - start > deadline:
                raise TimeoutError("runtime download exceeded its time limit")
            if now - last_progress >= 15:
                print(f"runtime download: {total / 1048576:.1f} MiB", flush=True)
                last_progress = now
    if length is not None and total != int(length):
        raise IOError("incomplete runtime archive")
    if sha256_file(part) != expected:
        raise ValueError("runtime archive SHA256 mismatch; archive not installed")
    part.replace(dest)
    return dest
