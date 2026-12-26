#!/usr/bin/env python3
"""Carry Chutuhao TTS word-level timing into the native authoring engines.

The gateway returns `words` with `token` / `start` / `end` alongside the audio.
Each native Skill expects that timing in its own format:

  - explainer-video: captions.json (`duration`, `cues`, `words[].text`)
  - huashu-motion:   assets/voice.words.json + `<script id="om-cues">`
  - lemo-opuscar:    words.json keyed by line id (`[[word, start, end], ...]`)

Todo generates the voice and provides the timing; the native Skill owns how
shots, cues and reveals are built from it. No audio element is injected into
OpenFilm scene pages — sound lives on the OpenFilm timeline.
"""
import argparse
import json
import re
import subprocess
from pathlib import Path

PUNCT_END = re.compile(r"[。！？!?；;，,、\.]$")
CUES_TAG = re.compile(r'<script\b[^>]*\bid\s*=\s*["\']om-cues["\'][^>]*>[\s\S]*?</script>', re.I)


def normalize_words(words):
    """Return [{token, start, end}] from gateway word timing."""
    rows = []
    for w in words or []:
        if not isinstance(w, dict):
            continue
        text = w.get("token") or w.get("text") or w.get("word") or ""
        if not isinstance(text, str) or not text.strip():
            continue
        start = w.get("start")
        end = w.get("end")
        if not isinstance(start, (int, float)):
            continue
        if not isinstance(end, (int, float)):
            duration = w.get("duration")
            if not isinstance(duration, (int, float)):
                continue
            end = start + duration
        if end <= start:
            continue
        rows.append({"token": text.strip(), "start": round(float(start), 3),
                     "end": round(float(end), 3)})
    return rows


def load_words(path):
    """Accept canonical timing JSON, raw gateway result, or a plain word list."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, list):
        payload = {"words": data, "duration": None, "voice": ""}
    elif isinstance(data, dict):
        payload = {
            "words": data.get("words") or [],
            "duration": data.get("duration"),
            "voice": data.get("voice") or "",
            "audio": data.get("audio") or "",
        }
        if "results" in data and isinstance(data["results"], list):
            for item in data["results"]:
                if isinstance(item, dict) and item.get("words"):
                    payload["words"] = payload["words"] or item["words"]
                    break
    else:
        payload = {"words": [], "duration": None, "voice": ""}
    payload["words"] = normalize_words(payload["words"])
    return payload


def probe_duration(audio):
    if not audio or not Path(audio).is_file():
        return None
    try:
        out = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(audio)],
            text=True, stderr=subprocess.DEVNULL, timeout=30).strip()
        return round(float(out), 3)
    except Exception:
        return None


def real_duration(words, duration=None, audio=None):
    """Prefer the measured audio duration, then the declared one, then last word."""
    measured = probe_duration(audio)
    if measured is not None:
        return measured
    if isinstance(duration, (int, float)) and duration > 0:
        return round(float(duration), 3)
    return round(max((w["end"] for w in words), default=0.0), 3)


def vtt_timestamp(seconds):
    seconds = max(0.0, float(seconds))
    h = int(seconds // 3600)
    m = int(seconds % 3600 // 60)
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"


def to_vtt(words):
    """One sentence cue, with in-cue per-word timestamps (OpenFilm VTT shape)."""
    rows = normalize_words(words)
    if not rows:
        return None
    lines = ["WEBVTT", ""]
    current = []
    for i, word in enumerate(rows):
        current.append(word)
        if not (PUNCT_END.search(word["token"]) or i == len(rows) - 1):
            continue
        body = current[0]["token"]
        for w in current[1:]:
            body += f"<{vtt_timestamp(w['start'])}>{w['token']}"
        lines += [f"{vtt_timestamp(current[0]['start'])} --> {vtt_timestamp(current[-1]['end'])}",
                  body, ""]
        current = []
    if current:
        body = current[0]["token"]
        for w in current[1:]:
            body += f"<{vtt_timestamp(w['start'])}>{w['token']}"
        lines += [f"{vtt_timestamp(current[0]['start'])} --> {vtt_timestamp(current[-1]['end'])}",
                  body, ""]
    return "\n".join(lines) + "\n"


def to_srt(words):
    """Sentence-level SRT for native Skill sidecars."""
    vtt = to_vtt(words)
    if not vtt:
        return None
    blocks = []
    for i, block in enumerate(vtt.strip().split("\n\n")[1:], 1):
        lines = block.splitlines()
        if len(lines) < 2:
            continue
        times = lines[0].replace(".", ",")
        text = re.sub(r"<\d{2}:\d{2}:\d{2}\.\d{3}>", "", lines[1])
        blocks.append(f"{i}\n{times}\n{text}\n")
    return "\n".join(blocks)


def sentences_of(words):
    """Group tokens into sentence spans for Huashu sidecars."""
    out = []
    current = []
    for i, w in enumerate(words):
        current.append(w)
        if PUNCT_END.search(w["token"]) or i == len(words) - 1:
            out.append({"text": "".join(x["token"] for x in current),
                        "start": current[0]["start"], "end": current[-1]["end"]})
            current = []
    return out


def to_explainer(words, duration, voice=""):
    """Explainer Video core/audio/tts_align.py captions.json shape."""
    sentences = sentences_of(words)
    return {
        "engine": "chutuhao",
        "voice": voice,
        "duration": duration,
        "cues": [{"start": s["start"], "end": s["end"], "text": s["text"],
                  "words": [{"text": w["token"], "start": w["start"], "end": w["end"]}
                            for w in words if s["start"] <= w["start"] <= s["end"]]}
                 for s in sentences],
        "words": [{"text": w["token"], "start": w["start"], "end": w["end"]} for w in words],
    }


def to_huashu_sidecar(words, duration, voice="", offset=0.0):
    """Huashu om voice assets/voice.words.json shape."""
    return {
        "source": "chutuhao",
        "voice": voice,
        "offset": offset,
        "duration": duration,
        "precision": "word",
        "sentences": [{"text": s["text"],
                       "start": round(s["start"] + offset, 3),
                       "end": round(s["end"] + offset, 3)} for s in sentences_of(words)],
        "words": [{"word": w["token"], "start": round(w["start"] + offset, 3),
                   "end": round(w["end"] + offset, 3)} for w in words],
    }


def to_huashu_cues(words, duration, voice="", offset=0.0):
    """Huashu `<script id="om-cues">` JSON shape used by OM.cue('词')."""
    sidecar = to_huashu_sidecar(words, duration, voice, offset)
    return {"source": sidecar["source"], "voice": voice, "offset": offset,
            "duration": duration, "precision": "word", "words": sidecar["words"]}


def to_lemo(words, line_ids=None):
    """Lemo core/tts/asr_check.py words.json shape: {line_id: [[word, start, end]]}."""
    if line_ids:
        ids = [str(x) for x in line_ids]
        if len(ids) == 1:
            return {ids[0]: [[w["token"], w["start"], w["end"]] for w in words]}
        # Evenly split tokens across declared lines when per-line boundaries are absent.
        size = max(1, (len(words) + len(ids) - 1) // len(ids))
        return {lid: [[w["token"], w["start"], w["end"]]
                      for w in words[i * size:(i + 1) * size]]
                for i, lid in enumerate(ids)}
    return {"voice": [[w["token"], w["start"], w["end"]] for w in words]}


def inject_om_cues(html, cues):
    """Replace or add the om-cues data block without adding an audio element."""
    tag = ('<script type="application/json" id="om-cues">'
           + json.dumps(cues, ensure_ascii=False).replace("<", "\\u003c")
           + '</script>')
    if CUES_TAG.search(html):
        return CUES_TAG.sub(lambda _: tag, html, count=1)
    for marker in ("</head>", "<script", "</body>"):
        at = html.find(marker)
        if at >= 0:
            return html[:at] + tag + "\n" + html[at:]
    return html + tag + "\n"


def write_timing(words, *, duration=None, voice="", out=None, audio=None):
    """Write the canonical timing file plus OpenFilm VTT and SRT."""
    dest = Path(out) if out else Path.cwd()
    dest.mkdir(parents=True, exist_ok=True)
    dur = real_duration(words, duration, audio)
    payload = {"duration": dur, "voice": voice,
               "audio": str(audio) if audio else "",
               "words": words}
    written = {}
    canonical = dest / "voice-timing.json"
    canonical.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    written["timing"] = str(canonical)
    vtt = to_vtt(words)
    if vtt:
        (dest / "voice.vtt").write_text(vtt, encoding="utf-8")
        written["vtt"] = str(dest / "voice.vtt")
    srt = to_srt(words)
    if srt:
        (dest / "voice.srt").write_text(srt, encoding="utf-8")
        written["srt"] = str(dest / "voice.srt")
    return written, dur


def project_to_engine(words, engine, *, project, duration=None, voice="", card_id="", line_ids=None):
    """Project real TTS timing into a prepared native work copy."""
    root = Path(project).resolve()
    dur = real_duration(words, duration)
    authoring = root / "assets" / "art-direction" / card_id / "authoring" if card_id else root
    authoring.mkdir(parents=True, exist_ok=True)
    written = {}
    if engine == "explainer-video":
        captions = to_explainer(words, dur, voice)
        (authoring / "captions.json").write_text(
            json.dumps(captions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        written["captions"] = str(authoring / "captions.json")
        srt = to_srt(words)
        if srt:
            (authoring / "captions.srt").write_text(srt, encoding="utf-8")
            written["srt"] = str(authoring / "captions.srt")
    elif engine == "huashu-motion":
        assets = authoring / "assets"
        assets.mkdir(parents=True, exist_ok=True)
        sidecar = to_huashu_sidecar(words, dur, voice)
        (assets / "voice.words.json").write_text(
            json.dumps(sidecar, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        written["sidecar"] = str(assets / "voice.words.json")
        scene = root / "assets" / "art-direction" / card_id / "scene.html" if card_id else root / "scene.html"
        if scene.is_file():
            html = scene.read_text(encoding="utf-8")
            updated = inject_om_cues(html, to_huashu_cues(words, dur, voice))
            if updated != html:
                scene.write_text(updated, encoding="utf-8")
                written["cues"] = str(scene)
        srt = to_srt(words)
        if srt:
            (assets / "voice.srt").write_text(srt, encoding="utf-8")
            written["srt"] = str(assets / "voice.srt")
    elif engine == "lemo-opuscar":
        (authoring / "words.json").write_text(
            json.dumps(to_lemo(words, line_ids), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        written["words"] = str(authoring / "words.json")
        (authoring / "timing.json").write_text(
            json.dumps({"duration": dur, "voice": voice,
                        "source": "chutuhao"}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        written["timing"] = str(authoring / "timing.json")
    else:
        raise ValueError("unknown native engine: " + str(engine))
    return written, dur


def main(argv=None):
    parser = argparse.ArgumentParser(description="Project Chutuhao word-level TTS timing into native authoring files")
    parser.add_argument("source", help="Canonical voice-timing JSON, gateway result, or word list JSON")
    parser.add_argument("--audio", help="Audio file to measure real duration with ffprobe")
    parser.add_argument("--voice", default="", help="Voice ID used for the recording")
    parser.add_argument("--duration", type=float, help="Declared duration (used if ffprobe unavailable)")
    parser.add_argument("--engine", choices=("explainer-video", "huashu-motion", "lemo-opuscar"))
    parser.add_argument("--project", help="Project root; required with --engine")
    parser.add_argument("--card-id", default="", help="Prepared card id under assets/art-direction/<cardId>")
    parser.add_argument("--line-ids", nargs="*", help="Lemo line ids corresponding to the narration lines")
    parser.add_argument("--out", help="Output directory for standalone sidecars")
    args = parser.parse_args(argv)

    payload = load_words(args.source)
    words = payload["words"]
    duration = real_duration(words, args.duration or payload.get("duration"), args.audio or payload.get("audio"))
    voice = args.voice or payload.get("voice") or ""
    if args.engine:
        if not args.project:
            parser.error("--engine requires --project")
        written, duration = project_to_engine(words, args.engine, project=args.project,
                                              duration=duration, voice=voice,
                                              card_id=args.card_id, line_ids=args.line_ids)
    else:
        written, duration = write_timing(words, duration=duration, voice=voice,
                                         out=args.out, audio=args.audio or payload.get("audio"))
    print(f"duration {duration:.3f}s  words {len(words)}")
    for kind, path in written.items():
        print(f"{kind} {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
