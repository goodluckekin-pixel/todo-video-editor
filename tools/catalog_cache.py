"""Build an /api/v1/art-direction/index-equivalent catalog from the backend library.

The Skill never bundles a case library: at runtime `scripts/art_direction.py index`
fetches this catalog from the authenticated backend endpoint and caches it at
~/.openfilm/art-direction-index.json. This helper is only for offline tests and
market-package validation, and never writes into skills/todo-video-editor/.
"""
import argparse
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LIB = ROOT.parent / "todo-product-studio" / "backend" / "art-direction-library"


def library_dir():
    return Path(os.environ.get("ART_DIRECTION_LIBRARY_DIR", str(DEFAULT_LIB)))


def source_for(card_id):
    if card_id.startswith("huashu-"):
        return "huashu-motion"
    if card_id.startswith("lemo-"):
        return "lemo-opuscar"
    if card_id.startswith("mg-"):
        return "mg-styles-15"
    return "explainer-video"


def source_path_for(card_id):
    if card_id.startswith("huashu-"):
        return "templates/" + card_id.removeprefix("huashu-") + "/template.json"
    if card_id.startswith("lemo-"):
        return "styles/" + card_id.removeprefix("lemo-") + "/STYLE.md"
    if card_id.startswith("mg-"):
        return "prompts/" + card_id.removeprefix("mg-") + ".md"
    return "styles/" + card_id + "/STYLE.md"


def backend_index(lib=None, brief=False):
    """Lightweight index: identity, keywords, source and original file location."""
    lib = Path(lib or library_dir())
    cards = []
    cats, scenes, deliveries = set(), set(), set()
    for rel, kind in (("visual-cases/INDEX.json", "case"),
                      ("style-grammars/INDEX.json", "style-grammar"),
                      ("mg-styles/INDEX.json", "mg-style")):
        raw = json.loads((lib / rel).read_text(encoding="utf-8"))
        for row in raw["cases"]:
            card = {
                "cardId": row["id"],
                "kind": row.get("kind") or kind,
                "name": row.get("name", ""),
                "nameEn": row.get("nameEn", ""),
                "category": row.get("category", ""),
                "scenes": row.get("scenes", []),
                "delivery": row.get("delivery", ""),
                "uses": row.get("uses", []),
                "source": source_for(row["id"]),
                "sourcePath": source_path_for(row["id"]),
                "license": row.get("license", ""),
            }
            if card["category"]:
                cats.add(card["category"])
            scenes.update(card["scenes"])
            if card["delivery"]:
                deliveries.add(card["delivery"])
            cards.append(card)
    return {
        "count": len(cards),
        "categories": sorted(cats),
        "scenes": sorted(scenes),
        "deliveries": sorted(deliveries),
        "cards": cards,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", help="write catalog JSON to this path (default: stdout)")
    parser.add_argument("--brief", action="store_true", help="omit grammar fields")
    args = parser.parse_args()
    text = json.dumps(backend_index(brief=args.brief), ensure_ascii=False, separators=(",", ":"))
    if args.out:
        target = Path(args.out)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        print(f"catalog cached: {target}")
    else:
        print(text)


if __name__ == "__main__":
    main()
