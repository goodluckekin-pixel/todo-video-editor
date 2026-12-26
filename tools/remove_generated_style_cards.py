"""Remove generated style descriptions while retaining source styles and search metadata."""
import json
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
if root.name != "art-direction-library":
    raise SystemExit("unexpected library root")
for name in ("visual-cases", "style-grammars"):
    file = root / name / "INDEX.json"
    data = json.loads(file.read_text(encoding="utf8"))
    for card in data["cases"]:
        card.pop("grammar", None)
        if card["id"].startswith("huashu-"):
            # Source template manifests carry the original description.
            card["detailPath"] = ""
            card["stylePath"] = ""
    file.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
for folder in (root / "visual-cases" / "cases").glob("huashu-*"):
    style = folder / "STYLE.md"
    if style.is_file():
        style.unlink()
