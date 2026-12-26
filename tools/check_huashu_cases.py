#!/usr/bin/env python3
"""Headless smoke check for huashu case implementations (no screenshots)."""
import argparse
import json
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "skills/todo-video-editor/visual-cases/cases"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

PROBE_HEAD = """<script>
window.__errs = [];
window.addEventListener('error', e => window.__errs.push(String(e.message)));
window.addEventListener('unhandledrejection', e => window.__errs.push('reject:'+String(e.reason)));
</script>
"""
PROBE_TAIL = """<script>
setTimeout(() => { try { if (window.seekTo) window.seekTo(2); } catch (e) { window.__errs.push('seekTo:'+e.message); } }, 400);
setTimeout(() => {
  document.title = 'CHECK:' + JSON.stringify({
    ready: !!window.READY, dur: window.DUR, hasSeek: typeof window.seekTo === 'function',
    errs: window.__errs.slice(0, 5)
  });
}, 1800);
</script>
"""


def check_file(src: Path) -> dict:
    html = src.read_text(encoding="utf-8")
    html = html.replace("<head>", "<head>" + PROBE_HEAD, 1)
    html = html.replace("</body>", PROBE_TAIL + "</body>", 1)
    target = src.parent / "_probe.html"
    try:
        target.write_text(html, encoding="utf-8")
        out = subprocess.check_output(
            [CHROME, "--headless=new", "--no-sandbox", "--disable-gpu",
             "--virtual-time-budget=3500", "--dump-dom", target.as_uri()],
            stderr=subprocess.DEVNULL, timeout=60).decode("utf-8", "replace")
    finally:
        target.unlink(missing_ok=True)
    m = re.search(r"<title>CHECK:(.*?)</title>", out, re.S)
    if not m:
        return {"id": src.name, "status": "NO_TITLE", "snippet": out[:200]}
    data = json.loads(m.group(1).replace("&quot;", '"'))
    data["id"] = src.name
    data["status"] = "OK" if data["ready"] and not data["errs"] else "FAIL"
    return data


def check_market(zip_path: Path) -> list[dict]:
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(tmp)
        files = sorted((Path(tmp) / "todo-video-editor/visual-cases").glob("code-huashu-*.html"))
        return [check_file(p) for p in files]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--market", type=Path, help="check extracted market zip instead of local cases")
    args = ap.parse_args()
    if args.market:
        results = check_market(args.market)
    else:
        results = [check_file(p) for p in sorted(CASES.glob("huashu-*/demo/index.html"))]
    for r in results:
        print(f"{r['status']:8s} {r['id']:34s} ready={r.get('ready')} dur={r.get('dur')} errs={r.get('errs','')}")
    bad = [r for r in results if r["status"] != "OK"]
    print(f"\n{len(results)-len(bad)}/{len(results)} OK")
    raise SystemExit(1 if bad else 0)


if __name__ == "__main__":
    main()
