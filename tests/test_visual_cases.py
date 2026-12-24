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
        self.assertIn("doorlessai/explainer-video", data["source"])
        self.assertIn("alchaincyf/huashu-motion", data["source"])
        self.assertTrue(data["sourceLicense"].startswith("MIT"))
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
        self.assertIn("huashu-motion", notice)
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
        # "烹饪菜谱" has no dedicated case: the library must not force a wrong match.
        self.assertEqual(search(load_index(), "烹饪菜谱"), [])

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

    def test_animation_reference_entry_points(self):
        guide = (SKILL / "references/visual-cases.md").read_text(encoding="utf-8")
        cases = {item["id"]: item for item in load_index()["cases"]}
        for name, functions in {
            "rise-fall-map-essay": ("arm", "head", "offer"),
            "nation-animated-chronicle": ("puppet", "court"),
            "fern-3d-crime-room": ("walk",),
        }.items():
            with self.subTest(case=name):
                row = next(line for line in guide.splitlines() if f"`{name}`" in line)
                code = (SKILL / cases[name]["codePath"]).read_text(encoding="utf-8")
                for fn in functions:
                    self.assertIn(f"`{fn}`", row)
                    self.assertIn(f"function {fn}(", code)

    def test_character_guide_and_motion_review(self):
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        path = "references/character-animation.md"
        self.assertIn(path, skill)
        self.assertTrue((SKILL / path).is_file())
        self.assertLess(skill.index("独立构思", skill.index("### 4.4")),
                        skill.index("visual-cases/INDEX.json"))
        self.assertIn("动作复核", skill)
        guide = (SKILL / "references/preview.md").read_text(encoding="utf-8")
        self.assertIn("重点动作与表演复核", guide)

    def test_art_direction_and_delivery_contract(self):
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        decisions = skill.split("### 4.4 ")[1].split("### 4.5 ")[0]
        options = skill.split("### 4.5 ")[1].split("### 4.6 ")[0]
        delivery = skill.split("### 4.7 ")[1].split("## 5.")[0]
        self.assertIn("references/art-direction.md", decisions)
        self.assertIn("可跳过检索", decisions)
        self.assertIn("内部筛选", options)
        self.assertIn("2～3 个", options)
        self.assertIn("跳过条件", options)
        self.assertIn("落实风格", delivery)
        guide = (SKILL / "references/art-direction.md").read_text(encoding="utf-8")
        self.assertIn("visual-cases.md", guide)
        cases = (SKILL / "references/visual-cases.md").read_text(encoding="utf-8")
        self.assertIn("### 审美启发", cases)
        self.assertIn("### 技术学习", cases)
        self.assertNotIn("即使已有基础实现也要查", skill)

    def test_reference_doc_contract(self):
        doc = (SKILL / "references" / "visual-cases.md").read_text(encoding="utf-8")
        for token in ("INDEX.json", "禁止全量加载", "frame(t)",
                      "preserveDrawingBuffer", "HUD", "安全区", "没有合适案例",
                      "学其方法，复用其技术", "demo/index.html"):
            self.assertIn(token, doc)

    def test_local_gallery_present_and_complete(self):
        # Local gallery must ship with the skill and stay self-contained so it
        # opens over file:// with no server and no network.
        self.assertTrue((VISUAL / "build_gallery.py").is_file())
        html_path = VISUAL / "index.html"
        self.assertTrue(html_path.is_file())
        html = html_path.read_text(encoding="utf-8")
        self.assertNotIn("__DATA__", html)  # generator placeholder must be rendered
        self.assertIn("const DATA", html)
        skill_doc = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("可点击的预览卡片", skill_doc)
        self.assertIn("对话里点不开", skill_doc)
        self.assertIn("可点击的预览卡片", (SKILL / "references" / "visual-cases.md").read_text(encoding="utf-8"))
        # Detail modal carries a copyable usage prompt driven by case id/name + ratio + topic.
        for token in ('id="topic"', 'id="copyPrompt"', 'id="promptText"',
                      "复制提示词", "用 explainer-video 的", "风格做一支"):
            self.assertIn(token, html)

        # Embedded data must cover every case and only reference previews that exist.
        import re
        m = re.search(r"const DATA\s*=\s*(\{.*?\});\s*\n", html, re.S)
        self.assertIsNotNone(m, "embedded DATA not found")
        data = json.loads(m.group(1))
        index = load_index()
        self.assertEqual(data["count"], index["count"])
        self.assertEqual(len(data["cases"]), index["count"])
        self.assertIn("MIT", data["license"])
        self.assertEqual(len(data["stations"]), 8)
        by_id = {c["id"]: c for c in data["cases"]}
        self.assertEqual(set(by_id), {c["id"] for c in index["cases"]})
        for c in data["cases"]:
            if c["preview"]:
                assertTrue = (VISUAL / "previews" / f"{c['id']}.webp").is_file()
                self.assertTrue(assertTrue, f"missing preview for {c['id']}")
            if c["sheet"]:
                self.assertTrue((VISUAL / "previews" / f"{c['id']}.sheet.webp").is_file(),
                                f"missing sheet for {c['id']}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
