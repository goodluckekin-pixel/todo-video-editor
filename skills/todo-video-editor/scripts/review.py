"""Plan composite review frames on the OpenFilm timeline (no rendering)."""
from html.parser import HTMLParser
import json
import math
from pathlib import Path
import shutil
import subprocess
from urllib.parse import parse_qs, unquote, urlsplit


class Tracks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hidden = []
        self.clips = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("section", "template"):
            self.hidden.append(tag == "template" or "hidden" in a)
        elif (tag in ("img", "video", "iframe") and self.hidden
              and not any(self.hidden) and "hidden" not in a):
            self.clips.append((tag, a))

    def handle_endtag(self, tag):
        if tag in ("section", "template") and self.hidden:
            self.hidden.pop()


def number(value):
    if isinstance(value, bool) or value is None:
        raise ValueError("expected seconds or speed")
    n = float(value)
    if not math.isfinite(n):
        raise ValueError("non-finite value")
    return n


def video_duration(path):
    from service import runtime_path_env
    probe = shutil.which("ffprobe", path=runtime_path_env()) or "ffprobe"
    if not path.is_file():
        raise ValueError(f"missing video: {path}")
    try:
        out = subprocess.run([probe, "-v", "error", "-protocol_whitelist", "file",
                              "-show_entries", "format=duration", "-of", "csv=p=0",
                              str(path.resolve())], capture_output=True, text=True,
                             check=True, timeout=20)
        return number(out.stdout.strip())
    except (OSError, subprocess.SubprocessError, ValueError) as e:
        raise ValueError(f"cannot probe {path}; check ffprobe or specify #t=in,out") from e


def interval(project, tag, a, durations):
    src = urlsplit(a.get("src") or "")
    if not src.path:
        raise ValueError("missing src")
    trim = parse_qs(src.fragment, keep_blank_values=True).get("t", ["0"])[0]
    left, _, right = trim.partition(",")
    start = number(a.get("at", "0"))
    speed = number(a.get("speed", "1")) if tag != "img" else 1
    offset = number(left)
    if right:
        stop = number(right)
    elif tag == "video" and not (src.scheme or src.netloc):
        path = project / unquote(src.path)
        if path not in durations:
            durations[path] = video_duration(path)
        stop = durations[path]
    else:
        raise ValueError("need explicit #t=in,out or use manual look times")
    if not 0.1 <= speed <= 100 or offset < 0 or stop <= offset:
        raise ValueError("invalid speed or trim")
    end = number(start + (stop - offset) / speed)
    if end <= max(0, start):
        raise ValueError("no visible interval")
    return start, end


def parse_shot_intervals(project):
    project = Path(project)
    parser = Tracks()
    parser.feed((project / "film.html").read_text(encoding="utf-8-sig"))
    parser.close()
    if not parser.clips:
        raise ValueError("no visible iframe, img or video clips in tracks")
    config = project / "review-times.json"
    points = json.loads(config.read_text(encoding="utf-8-sig")) if config.is_file() else {}
    if not isinstance(points, dict):
        raise ValueError("review-times.json must map clip ids to lists of seconds")
    reserved = {a.get("id") for _, a in parser.clips}
    shots, ids, durations = [], set(), {}
    for index, (tag, a) in enumerate(parser.clips, 1):
        name = a.get("id") or f"s{index}"
        while not a.get("id") and name in reserved | ids:
            name = "_" + name
        if name in ids:
            raise ValueError(f"duplicate clip id {name}; assign distinct ids")
        ids.add(name)
        try:
            start, end = interval(project, tag, a, durations)
            times = points.get(name, [])
            if name in points and (not a.get("id") or not isinstance(times, list) or not times):
                raise ValueError("review-times.json needs an explicit clip id and a nonempty list")
            if any(type(t) not in (float, int) or not 0 <= t < end - start
                   or not 0 <= start + t < end for t in times):
                raise ValueError("review time outside visible clip")
            shot = dict(id=name, start=max(0, start), end=end)
            if times:
                shot["review"] = sorted({start + t for t in times})
            shots.append(shot)
        except (ValueError, OverflowError) as e:
            raise ValueError(f"{tag} {name}: {e}") from e
    unknown = points.keys() - ids
    if unknown:
        raise ValueError("unknown review clip ids: " + ", ".join(sorted(unknown)))
    return sorted(shots, key=lambda s: s["start"])


def _samples(shots, strict):
    result = []
    for shot in shots:
        a, b = shot["start"], shot["end"]
        length = b - a
        candidates = []
        if strict:
            candidates.extend([("start", "开始", a + min(.5, .15 * length)),
                               ("mid", "中段", a + .5 * length)])
        if shot.get("review"):
            candidates.extend((f"review{i}", "指定关键帧", t)
                              for i, t in enumerate(shot["review"], 1))
        else:
            candidates.append(("expanded", "估算检查点", a + .65 * length))
        if strict:
            candidates.append(("end", "结束前", b - min(.06, .02 * length)))
        # Keep a requested point even when it coincides with a strict sample.
        by_time = {}
        for key, label, t in candidates:
            stamp = f"{t:.9f}".rstrip("0").rstrip(".")
            if not a <= float(stamp) < b:
                stamp = str(t)
            if stamp not in by_time or key.startswith("review"):
                by_time[stamp] = dict(shot_id=shot["id"], key=key, label=label, t=t, time=stamp)
        result.extend(by_time.values())
    return result


def strict_sample_times(shots):
    return _samples(shots, True)


def expanded_sample_times(shots):
    return _samples(shots, False)
