"""Offline retrieval and shared-runtime checks over the cached backend catalog."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "todo-video-editor"
LIB = ROOT.parent / "todo-product-studio" / "backend" / "art-direction-library"
sys.path.insert(0, str(SKILL / "scripts"))
sys.path.insert(0, str(ROOT / "tools"))
import search_cases as cases  # noqa: E402
from catalog_cache import backend_index  # noqa: E402


class ReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.cache = Path(cls.tmp.name) / "art-direction-index.json"
        cls.cache.write_text(json.dumps(backend_index(), ensure_ascii=False, separators=(",", ":")),
                             encoding="utf-8")
        cls.original_index = cases.INDEX_FILE
        cases.INDEX_FILE = cls.cache

    @classmethod
    def tearDownClass(cls):
        cases.INDEX_FILE = cls.original_index
        cls.tmp.cleanup()

    def test_cached_catalog_coverage(self):
        case_cards, style_cards, mg_cards = cases.load_catalog()
        self.assertEqual(len(case_cards), 145)
        self.assertEqual(len(style_cards), 59)
        self.assertEqual(len(mg_cards), 15)
        self.assertEqual(len({c["cardId"] for c in case_cards + style_cards + mg_cards}), 219)
        for card in case_cards + style_cards + mg_cards:
            self.assertTrue(card.get("scenes") and card.get("delivery"))
            self.assertTrue(card.get("source") and card.get("sourcePath"))
            self.assertTrue(card.get("license"))
            for rewritten in ("grammar", "description", "codePath", "stylePath"):
                self.assertNotIn(rewritten, card)
        self.assertTrue(all(c["source"] == "mg-styles-15" for c in mg_cards))

    def test_queries_and_grammar_cards(self):
        for term, facet in (("空间缩放", "expression"), ("剪纸", "art"), ("口播", "expression")):
            found = cases.search(term, facet)
            self.assertTrue(1 <= len(found) <= 5)
            for entry in found:
                self.assertTrue(entry["matched"])
                self.assertNotIn("grammar", entry)
                self.assertIn("artDirection", entry)
        # The cached catalog carries grammar cards, not per-line source indexes.
        self.assertEqual(cases.search("跑步", "tech"), [])
        self.assertEqual(cases.search("nation-animated-chronicle")[0]["id"], "nation-animated-chronicle")

    def test_topic_shortlist(self):
        for query in ("微信消息跨洋", "一条微信消息如何跨越大洋到达另一个国家", "海底光缆 地球"):
            first = cases.search(query, limit=5)[0]
            self.assertEqual(first["id"], "3d-globe-network")
            self.assertIn("题材线索", first["matched"])
        self.assertFalse(cases.search("微信消息跨洋", "tech"))
        self.assertFalse(cases.search("关于旮旯龘龘的视频"))
        many = cases.search("绘本 剪纸 光影")
        self.assertGreater(len(many), 3)
        self.assertLessEqual(len(many), 5)

    def test_genre_and_topic(self):
        self.assertTrue(cases.search("科普"))
        for query in ("科普 跨洋通信", "科普 光缆剖面", "微信消息跨洋科普视频"):
            best = cases.search(query)[0]
            self.assertEqual(best["id"], "3d-globe-network")
            self.assertIn("题材线索", best["matched"])
        self.assertEqual(cases.search("zzyy-no-such-thing"), [])
        self.assertTrue(cases.search("科普 飞机"))

    def test_result_limit_cap(self):
        script = SKILL / "scripts/search_cases.py"
        env = dict(os.environ, ART_DIRECTION_INDEX=str(self.cache))
        bad = subprocess.run([sys.executable, "-X", "utf8", str(script),
                              "绘本", "剪纸", "光影", "--limit", "6"],
                             env=env, capture_output=True, text=True)
        self.assertNotEqual(bad.returncode, 0)
        ok = subprocess.run([sys.executable, "-X", "utf8", str(script),
                             "绘本", "剪纸", "光影"],
                            env=env, capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertLessEqual(len(json.loads(ok.stdout)), 5)

    def test_shared_runtime_and_guides(self):
        self.assertTrue((LIB / "visual-cases/shared/gsap.min.js").is_file())
        self.assertTrue((LIB / "visual-cases/shared/clip/clip.js").is_file())
        self.assertTrue((LIB / "visual-cases/shared/art-motion/engine.js").is_file())
        self.assertFalse((SKILL / "animation-library").exists())
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        docs = ["onboarding", "runtime", "performance", "art-direction-service", "media", "preview"]
        for guide in docs:
            self.assertIn(f"references/{guide}.md", skill)
            self.assertTrue((SKILL / "references" / f"{guide}.md").is_file())
        self.assertEqual({p.name for p in (SKILL / "references").glob("*.md")},
                         {f"{name}.md" for name in docs})


if __name__ == "__main__":
    unittest.main(verbosity=2)
