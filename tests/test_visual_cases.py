"""Offline regression tests for the bundled visual reference case library.

No OpenFilm, network, login or media charges are involved. These tests verify
the case library is complete, the unified index is parseable, scenario search
works, and the SKILL.md retrieval hook is present without touching other flows.
"""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "todo-video-editor"
VISUAL = SKILL / "visual-cases"
INDEX = VISUAL / "INDEX.json"
CASES = VISUAL / "cases"


def load_index():
    return json.loads(INDEX.read_text(encoding="utf-8"))


def search(index, keyword):
    kw = keyword.lower()
    hits = []
    for case in index["cases"]:
        blob = " ".join([
            case.get("name", ""), case.get("description", ""),
            " ".join(case.get("videoTypes", [])),
            case.get("visualStyle", ""), case.get("animation", ""),
            " ".join(case.get("techniques", [])),
        ])
        if kw in blob.lower():
            hits.append(case["id"])
    return hits


class VisualCaseTests(unittest.TestCase):
    def test_index_parseable_and_fields(self):
        data = load_index()
        self.assertEqual(data["schema"], "todo-video-editor.visual-cases/1")
        self.assertEqual(data["source"], "https://github.com/doorlessai/explainer-video")
        self.assertEqual(data["sourceLicense"], "MIT")
        self.assertGreaterEqual(data["count"], 132)
        self.assertEqual(len(data["cases"]), data["count"])
        required = {
            "id", "name", "description", "videoTypes", "visualStyle", "animation",
            "techniques", "camera", "codePath", "demoPath", "openfilmFit",
            "license", "thirdPartyAssets", "detailPath", "metaPath",
        }
        for case in data["cases"]:
            self.assertTrue(required.issubset(case), case.get("id"))
            self.assertTrue(case["license"])
            self.assertTrue(case["openfilmFit"])

    def test_all_case_files_present(self):
        data = load_index()
        ids = set()
        for case in data["cases"]:
            cid = case["id"]
            ids.add(cid)
            base = CASES / cid
            self.assertTrue((base / "STYLE.md").is_file(), cid)
            self.assertTrue((base / "style.json").is_file(), cid)
            self.assertTrue((base / "demo" / "index.html").is_file(), cid)
            # detailPath/codePath are relative to the Skill root.
            self.assertTrue((SKILL / case["detailPath"]).is_file(), cid)
            self.assertTrue((SKILL / case["codePath"]).is_file(), cid)
        self.assertEqual(len(ids), data["count"])
        self.assertEqual(len(list(CASES.glob("*/STYLE.md"))), data["count"])

    def test_license_files_present(self):
        self.assertTrue((VISUAL / "LICENSE-explainer-video.txt").is_file())
        notice = (SKILL / "NOTICE.md").read_text(encoding="utf-8")
        self.assertIn("explainer-video", notice)
        self.assertIn("Crazy Mei", notice)
        self.assertIn("MIT License", notice)

    def test_scenario_search_hits(self):
        data = load_index()
        scenarios = {
            "二维科普动画": "算法",
            "三维机械原理": "机械",
            "火柴人趣味": "火柴人",
            "历史地图解说": "地图",
            "产品展示": "产品",
        }
        for label, kw in scenarios.items():
            hits = search(data, kw)
            self.assertTrue(hits, f"no case matched scenario {label} ({kw})")

    def test_no_match_falls_back(self):
        # "口播" has no dedicated case: the library must not force a wrong match.
        self.assertEqual(search(load_index(), "口播"), [])

    def test_skill_hooks_present_and_minimal(self):
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("references/visual-cases.md", skill)
        self.assertIn("visual-cases/INDEX.json", skill)
        self.assertIn("按需参考案例", skill)
        self.assertIn("学其方法、复用其技术", skill)
        self.assertIn("主题、受众、难度或用途词", skill)
        self.assertIn("是否需要提供 2～3 个音色试听", skill)
        self.assertIn("直接由 AI", skill)
        # Confirmation node structure and priority are unchanged.
        self.assertIn("### 4.4 智能视觉决策", skill)
        self.assertIn("### 4.5 确认节点二：视觉风格选择", skill)
        self.assertIn("### 4.6 确认节点三：音色试听", skill)
        self.assertIn("### 4.7 正式制作与验收", skill)

    def test_reference_doc_contract(self):
        doc = (SKILL / "references" / "visual-cases.md").read_text(encoding="utf-8")
        for token in ("INDEX.json", "禁止全量加载", "frame(t)",
                      "preserveDrawingBuffer", "HUD", "安全区", "没有合适案例",
                      "学其方法，复用其技术", "demo/index.html"):
            self.assertIn(token, doc)


if __name__ == "__main__":
    unittest.main(verbosity=2)
