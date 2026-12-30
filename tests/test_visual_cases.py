"""Regression tests for the backend-hosted art-direction library and Skill client.

No OpenFilm, network, login or media charges are involved. The full example
library lives in todo-product-studio/backend/art-direction-library; the Skill
bundles no case files and reads an authenticated catalog cache instead.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "todo-video-editor"
LIB = ROOT.parent / "todo-product-studio" / "backend" / "art-direction-library"
VISUAL = LIB / "visual-cases"
STYLE_GRAMMARS = LIB / "style-grammars"
sys.path.insert(0, str(ROOT / "tools"))
from catalog_cache import backend_index  # noqa: E402

GRAMMAR_KEYS = {"informationShape", "visualSyntax", "motionSyntax", "useWhen",
                "avoidWhen", "antiPatterns", "minimalMechanism"}
SCENE_LABELS = {
    "知识讲解/科普教学", "口播配套", "产品发布/界面演示", "数据叙事/图表对比",
    "商业拆解/行业分析", "纪实调查/新闻剪辑", "时间线/历史演变",
    "机制拆解/原理剖面", "故事叙事/角色表演", "Showreel/片头",
}
DELIVERIES = {"口播出镜", "字幕静音可读", "音乐节拍驱动", "旁白驱动", "无解说纯画面"}


def load_index(relative):
    return json.loads((LIB / relative).read_text(encoding="utf-8"))


class BackendLibraryTests(unittest.TestCase):
    def test_skill_bundles_no_case_library(self):
        for name in ("visual-cases", "style-grammars", "mg-styles", "runtime", "explainer", "scripts/prepare-case.mjs"):
            self.assertFalse((SKILL / name).exists(), name)
        self.assertTrue((LIB / "tools/prepare-case.mjs").is_file())

    def test_case_index_and_demo_files_complete(self):
        data = load_index("visual-cases/INDEX.json")
        self.assertEqual(data["schema"], "todo-video-editor.visual-cases/1")
        self.assertIn("doorlessai/explainer-video", data["source"])
        self.assertIn("alchaincyf/huashu-motion", data["source"])
        self.assertTrue(data["sourceLicense"].startswith("MIT"))
        self.assertEqual(data["count"], 145)
        self.assertEqual(len(data["cases"]), data["count"])
        required = {"id", "name", "description", "videoTypes", "visualStyle", "animation",
                    "techniques", "camera", "codePath", "demoPath", "openfilmFit",
                    "license", "thirdPartyAssets", "detailPath", "metaPath",
                    "scenes", "delivery"}
        for case in data["cases"]:
            with self.subTest(case=case["id"]):
                self.assertTrue(required.issubset(case))
                self.assertTrue(case["license"])
                self.assertTrue(case["openfilmFit"])
                self.assertNotIn("grammar", case)
                self.assertTrue(case["scenes"] and set(case["scenes"]) <= SCENE_LABELS)
                self.assertIn(case["delivery"], DELIVERIES)
                base = VISUAL / "cases" / case["id"]
                self.assertEqual((base / "STYLE.md").is_file(), not case["id"].startswith("huashu-"))
                self.assertTrue((base / "style.json").is_file(), case["id"])
                self.assertTrue((base / "demo" / "index.html").is_file(), case["id"])
        self.assertEqual(len(list((VISUAL / "cases").glob("*/STYLE.md"))), 132)
        self.assertFalse((VISUAL / "previews").exists())
        self.assertFalse((VISUAL / "index.html").exists())
        self.assertFalse((VISUAL / "build_gallery.py").exists())

    def test_style_grammar_library(self):
        data = load_index("style-grammars/INDEX.json")
        self.assertEqual(data["schema"], "todo-video-editor.style-grammars/1")
        self.assertEqual(data["count"], 59)
        self.assertEqual(len(data["cases"]), 59)
        self.assertIn("LemoLab/lemo-opuscar", data["source"])
        for row in data["cases"]:
            with self.subTest(style=row["id"]):
                self.assertEqual(row.get("kind", "style-grammar"), "style-grammar")
                self.assertNotIn("grammar", row)
                self.assertTrue(row["scenes"] and set(row["scenes"]) <= SCENE_LABELS)
                self.assertIn(row.get("delivery"), DELIVERIES)
                self.assertTrue(row.get("usesRaw"))
                self.assertTrue((LIB / row["stylePath"]).is_file(), row["id"])
        self.assertTrue((VISUAL / "LICENSE-explainer-video.txt").is_file())
        self.assertTrue((STYLE_GRAMMARS / "LICENSE-lemo-opuscar.txt").is_file())
        style_dir = LIB / "style-grammars" / "styles"
        self.assertFalse(list(style_dir.rglob("*.jpg")))
        self.assertFalse(list(style_dir.rglob("*.mp4")))
        self.assertFalse(list(style_dir.rglob("*.ttf")))
        self.assertFalse(list(style_dir.rglob("demo")))

    def test_mg_style_library(self):
        data = load_index("mg-styles/INDEX.json")
        self.assertEqual(data["count"], 15)
        self.assertEqual(len(data["cases"]), 15)
        self.assertIn("Vincentwei1021/mg-styles-15", data["source"])
        self.assertTrue((LIB / "mg-styles/LICENSE-mg-styles-15.txt").is_file())
        routes = json.loads((LIB / "native/routes.json").read_text(encoding="utf-8"))
        demos = 0
        for row in data["cases"]:
            with self.subTest(style=row["id"]):
                self.assertEqual(row["kind"], "mg-style")
                self.assertTrue(row["scenes"] and set(row["scenes"]) <= SCENE_LABELS)
                self.assertIn(row["delivery"], DELIVERIES)
                self.assertTrue(row["license"])
                self.assertTrue((LIB / row["stylePath"]).is_file(), row["id"])
                self.assertEqual(routes[row["id"]], "mg-styles-15")
                native = LIB / "native/mg-styles-15/cases" / row["id"]
                self.assertTrue((native / "STYLE.md").is_file(), row["id"])
                demo = LIB / row["codePath"]
                self.assertEqual(demo.is_file(), row.get("demoBundled", False), row["id"])
                if demo.is_file():
                    demos += 1
                    self.assertTrue((native / "technique/DEMO.md").is_file(), row["id"])
        self.assertEqual(demos, 2)
        common = LIB / "native/mg-styles-15/common"
        for name in ("SKILL.md", "LICENSE", "README.zh-CN.md", "rubric.md", "template.md"):
            self.assertTrue((common / name).is_file(), name)

    def test_runtime_references_resolve(self):
        import re
        data = load_index("visual-cases/INDEX.json")
        refs = 0
        for case in data["cases"]:
            page = LIB / case["codePath"]
            src = page.read_text(encoding="utf-8")
            for rel in re.findall(r'(?:src|href)="([^"]*shared/[^"#?]+)"', src):
                target = (page.parent / rel).resolve()
                self.assertTrue(target.is_file(), f"{case['id']}: {rel}")
                refs += 1
        self.assertGreaterEqual(refs, 100)

    def test_backend_index_shape(self):
        idx = backend_index()
        self.assertEqual(idx["count"], 219)
        self.assertEqual(len(idx["cards"]), 219)
        self.assertEqual(len(idx["scenes"]), 10)
        self.assertEqual(len(idx["deliveries"]), 5)
        self.assertTrue(idx["categories"])
        for card in idx["cards"]:
            self.assertTrue(card.get("source") and card.get("sourcePath"))
            for rewritten in ("demoPath", "stylePath", "codePath", "grammar", "description"):
                self.assertNotIn(rewritten, card)
        briefing = backend_index(brief=True)
        self.assertEqual(briefing["count"], 219)
        self.assertEqual(briefing["cards"], idx["cards"])

    def test_license_attribution(self):
        notice = (SKILL / "NOTICE.md").read_text(encoding="utf-8")
        for token in ("OpenFilm", "explainer-video", "Crazy Mei", "huashu-motion",
                      "lemo-opuscar", "LemoLab", "mg-styles-15", "Vincentwei1021",
                      "MIT License", "后端示例库"):
            self.assertIn(token, notice)
        for copyright_line in ("Copyright (c) 2026 Crazy Mei (@CrazyKaomei / github.com/kaomei)",
                               "Copyright (c) 2026 Huashu",
                               "Copyright (c) 2026 LemoLab",
                               "Copyright (c) 2026 Vincentwei1021"):
            self.assertIn(copyright_line, notice)
        self.assertTrue((LIB / "visual-cases/shared/THREE-LICENSE.txt").is_file())
        self.assertTrue((LIB / "native/huashu-motion/fonts/OFL.txt").is_file())
        self.assertTrue((LIB / "native/huashu-motion/fonts/LICENSES.md").is_file())
        self.assertNotIn("[完整许可](visual-cases/", notice)


class CatalogCacheSearchTests(unittest.TestCase):
    """search_cases.py reads only the cached backend catalog JSON."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.cache = Path(cls.tmp.name) / "art-direction-index.json"
        cls.cache.write_text(json.dumps(backend_index(), ensure_ascii=False, separators=(",", ":")),
                             encoding="utf-8")
        cls.env = dict(os.environ, ART_DIRECTION_INDEX=str(cls.cache))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_search(self, *args):
        out = subprocess.check_output(
            [sys.executable, "-X", "utf8", "-B", "scripts/search_cases.py", *args],
            cwd=SKILL, env=self.env,
        )
        return json.loads(out)

    def test_route_filter(self):
        for engine, card in [("lemo-opuscar", "lemo-swiss-motion"),
                             ("huashu-motion", "huashu-math-3b1b"),
                             ("explainer-video", "bazbattles-war-parchment"),
                             ("mg-styles-15", "mg-01-flat-vector")]:
            hits = self.run_search(card, "--engine", engine)
            self.assertEqual(hits[0]["id"], card)
            self.assertTrue(all(h["engine"] == engine for h in hits))
        self.assertEqual(self.run_search("3Blue1Brown", "二分查找")[0]["id"], "huashu-math-3b1b")

    def test_scenario_and_grammar_search(self):
        hits = self.run_search("科普", "跨洋通信", "海底光缆", "--limit", "5")
        self.assertTrue(hits)
        self.assertEqual(hits[0]["id"], "3d-globe-network")
        self.assertNotIn("grammar", hits[0])
        self.assertTrue(all("artDirection" in h and "_score" not in h for h in hits))
        self.assertTrue(all(not any(k in h for k in ("cover", "sheet", "code", "stylePath")) for h in hits))

        huashu = self.run_search("动态文字", "清单")
        self.assertEqual(huashu[0]["id"], "huashu-kinetic-type")

        styles = self.run_search("瑞士", "网格", "排版", "--facet", "style")
        self.assertEqual(styles[0]["id"], "lemo-swiss-motion")
        self.assertEqual(styles[0]["kind"], "style-grammar")

    def test_mg_style_search(self):
        hits = self.run_search("扁平矢量", "--engine", "mg-styles-15")
        self.assertEqual(hits[0]["id"], "mg-01-flat-vector")
        self.assertEqual(hits[0]["kind"], "mg-style")
        self.assertEqual(hits[0]["engine"], "mg-styles-15")
        self.assertTrue(all(h["engine"] == "mg-styles-15" for h in hits))
        exact = self.run_search("mg-20-pixel")
        self.assertEqual(exact[0]["id"], "mg-20-pixel")
        self.assertEqual(exact[0]["kind"], "mg-style")

    def test_scene_and_delivery_tags(self):
        hits = self.run_search("--scene", "口播", "--limit", "5")
        self.assertTrue(hits)
        self.assertTrue(all("口播配套" in h["scenes"] for h in hits))
        self.assertTrue(any(h["id"] == "huashu-talking-head" for h in hits))

    def test_missing_cache_error(self):
        env = dict(os.environ, ART_DIRECTION_INDEX=str(Path(self.tmp.name) / "missing.json"))
        proc = subprocess.run([sys.executable, "-X", "utf8", "-B", "scripts/search_cases.py", "科普"],
                              cwd=SKILL, env=env, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("art_direction.py index", proc.stderr)


class ArtDirectionServiceTests(unittest.TestCase):
    """Authenticated Skill-side client for the backend art-direction service."""

    def test_client_and_guide_present(self):
        client = (SKILL / "scripts/art_direction.py").read_text(encoding="utf-8")
        self.assertIn("Authorization", client)
        self.assertIn('"Authorization": "Bearer " + token', client)
        self.assertIn("ART_DIRECTION_TOKEN", client)
        self.assertIn("ART_DIRECTION_INDEX", client)
        self.assertIn("def cmd_index", client)
        self.assertIn("art_direction", (SKILL / "scripts/python.mjs").read_text(encoding="utf-8"))
        guide = (SKILL / "references/art-direction-service.md").read_text(encoding="utf-8")
        for token in ("服务提供方", "用途", "授权方式", "费用与额度", "主要限制",
                      "api.chutuhao.com", "ART_DIRECTION_API", "ART_DIRECTION_TOKEN",
                      "Bearer", "ART_DIRECTION_INDEX", "index", "package", "validate", "离线降级"):
            self.assertIn(token, guide)
        self.assertIn("references/art-direction-service.md", (SKILL / "SKILL.md").read_text(encoding="utf-8"))

    def test_skill_main_chain_uses_backend_package(self):
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        search = skill.split("### 4.3 ")[1].split("### 4.4 ")[0]
        options = skill.split("### 4.4 ")[1].split("### 4.5 ")[0]
        prepare = skill.split("### 4.6 ")[1].split("### 4.7 ")[0]
        creation = skill.split("### 4.7 ")[1].split("### 4.8 ")[0]
        review = skill.split("### 4.8 ")[1].split("## 5.")[0]
        self.assertIn("art_direction index", search)
        self.assertIn("art_direction.py resolve", search)
        self.assertIn("内部筛选", options)
        self.assertIn("art_direction prepare <cardId>", prepare)
        self.assertIn("一个来源主导", creation)
        self.assertIn("voice_timing.py", creation)
        self.assertIn("节奏、信息密度随题材变化", creation)
        self.assertIn("授权上传指定镜头 HTML", creation)
        self.assertIn("art_direction validate <cardId>", creation)
        self.assertNotIn("### 4.3 确认节点一：分镜文稿", skill)
        self.assertNotIn("### 4.4 智能视觉决策", skill)

    def test_client_http_contract(self):
        import http.server
        import threading

        seen_headers = []
        index_payload = backend_index()
        token = "test-only-token-value-for-local-mock"

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def _send(self, code, payload):
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _authorized(self):
                seen_headers.append(self.headers.get("Authorization", ""))
                if self.headers.get("Authorization") != "Bearer " + token:
                    self._send(401, {"ok": False, "error": {"code": "auth.unauthorized", "message": "unauthorized"}})
                    return False
                return True

            def do_GET(self):
                if not self._authorized():
                    return
                if self.path.startswith("/index"):
                    self._send(200, {"ok": True, "data": {"index": index_payload}})
                elif self.path == "/catalog":
                    self._send(200, {"ok": True, "data": {"catalog": {"total": 219}}})
                elif self.path.startswith("/resolve"):
                    self._send(200, {"ok": True, "data": {"count": 1, "candidates": [{"cardId": "huashu-talking-head"}]}})
                elif self.path.endswith("/nope"):
                    self._send(404, {"ok": False, "error": {"code": "art_direction.card_not_found", "message": "not found"}})
                elif self.path.startswith("/packages/"):
                    self._send(200, {"ok": True, "data": {"package": {"spec": {"cardId": "huashu-talking-head"},
                                                                      "editPolicy": {"mustKeep": ["风格"]}}}})
                else:
                    self._send(404, {"ok": False, "error": {"code": "art_direction.card_not_found", "message": "not found"}})

            def do_POST(self):
                if not self._authorized():
                    return
                payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                self._send(200, {"ok": True, "data": {"report": {"passed": bool(payload.get("cardId")), "issues": []}}})

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        client = str(SKILL / "scripts/art_direction.py")
        env = dict(os.environ, ART_DIRECTION_API=f"http://127.0.0.1:{server.server_port}",
                   ART_DIRECTION_TOKEN=token)
        no_token_env = {k: v for k, v in env.items() if k != "ART_DIRECTION_TOKEN"}
        no_token_env["OPENFILM_HOME"] = str(Path(tempfile.mkdtemp(prefix="no-creds-")))
        try:
            def run(*args, custom_env=None):
                out = subprocess.check_output([sys.executable, "-X", "utf8", "-B", client, *args],
                                              env=custom_env or env)
                return json.loads(out)

            with tempfile.TemporaryDirectory() as tmp:
                cache = Path(tmp) / "index.json"
                idx = run("index", "--out", str(cache))
                self.assertEqual(idx["count"], 219)
                cached = json.loads(cache.read_text(encoding="utf-8"))
                self.assertEqual(cached["count"], 219)
                self.assertEqual(len(cached["cards"]), 219)
            self.assertEqual(run("catalog")["catalog"]["total"], 219)
            self.assertEqual(run("resolve", "--scene", "口播", "--limit", "5")["candidates"][0]["cardId"],
                             "huashu-talking-head")
            self.assertEqual(run("package", "huashu-talking-head")["package"]["spec"]["cardId"],
                             "huashu-talking-head")
            validated = subprocess.run([sys.executable, "-X", "utf8", "-B", client,
                                        "validate", "huashu-talking-head", "--file", "-"],
                                       env=env, input="window.seekTo = (t) => {};",
                                       capture_output=True, text=True, check=True)
            self.assertTrue(json.loads(validated.stdout)["report"]["passed"])
            self.assertTrue(all(h == "Bearer " + token for h in seen_headers))
            missing = subprocess.run([sys.executable, "-X", "utf8", "-B", client, "package", "nope"],
                                     env=env, capture_output=True, text=True)
            self.assertEqual(missing.returncode, 2)
            self.assertIn("art_direction.card_not_found", missing.stderr)
            unauthorized = subprocess.run([sys.executable, "-X", "utf8", "-B", client, "catalog"],
                                          env=no_token_env, capture_output=True, text=True)
            self.assertEqual(unauthorized.returncode, 2)
            self.assertIn("service.py login", unauthorized.stderr)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)


class SkillContractTests(unittest.TestCase):
    def test_candidates_can_be_shown_with_missing_audience(self):
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        intake = skill.split("### 4.1 ")[1].split("### 4.2 ")[0]
        lookup = skill.split("### 4.3 ")[1].split("### 4.4 ")[0]
        selection = skill.split("### 4.4 ")[1].split("### 4.5 ")[0]
        self.assertIn("同一轮先用已知主题和偏好检索", intake)
        self.assertIn("一次回答缺失信息和风格选择", intake)
        self.assertIn("不得创建项目", intake)
        self.assertIn("已有目录缓存", lookup)
        self.assertIn("不得虚构案例 ID", lookup)
        self.assertIn("无需重复展示或再次确认", selection)

    def test_skill_hooks_present_and_minimal(self):
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        for token in ("references/visual-cases.md", "references/art-direction-service.md",
                      "一个来源主导", "创作自由", "调用原版 Skill，Todo 提供能力",
                      "主题、受众、难度或用途词", "是否需要提供 2～3 个音色试听",
                      "直接由 AI", "### 4.4 确认节点：视觉风格选择",
                      "### 4.5 音色试听", "### 4.7 原生引擎创作 + OpenFilm 适配",
                      "### 4.8 抽帧验收", "### 4.9 Studio 预览交付"):
            self.assertIn(token, skill)
        self.assertNotIn("visual-cases/INDEX.json", skill)
        self.assertNotIn("style-grammars/INDEX.json", skill)

    def test_art_direction_and_delivery_contract(self):
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        options = skill.split("### 4.4 ")[1].split("### 4.5 ")[0]
        creation = skill.split("### 4.7 ")[1].split("### 4.8 ")[0]
        review = skill.split("### 4.8 ")[1].split("## 5.")[0]
        self.assertIn("references/art-direction.md", creation)
        self.assertIn("可跳过检索", skill)
        self.assertIn("内部筛选", options)
        self.assertIn("最多 5 个", options)
        self.assertIn("不截断到 3 个", options)
        self.assertIn("跳过条件", options)
        self.assertIn("词级时间戳回填", creation)
        self.assertIn("voice_timing.py", creation)
        self.assertIn("声音与词级核对", review)
        guide = (SKILL / "references/art-direction.md").read_text(encoding="utf-8")
        self.assertIn("visual-cases.md", guide)
        cases = (SKILL / "references/visual-cases.md").read_text(encoding="utf-8")
        self.assertIn("Explainer Video", cases)
        self.assertIn("TREATMENT.md", cases)
        self.assertIn("voice_timing.py", cases)
        self.assertNotIn("即使已有基础实现也要查", skill)

    def test_reference_doc_contract(self):
        doc = (SKILL / "references" / "visual-cases.md").read_text(encoding="utf-8")
        for token in ("art_direction.py index",  "frame(t)",
                      "preserveDrawingBuffer", "HUD", "安全区", "没有合适候选",
                      "scene.html", "template.json"):
            self.assertIn(token, doc)
        self.assertNotIn("facets.json", doc)
        self.assertNotIn("## 扩展案例库", doc)
        # Every relative markdown link in the bundled skill resolves.
        for md in (SKILL / "references").glob("*.md"):
            for rel in re.findall(r"\]\((?!https?://)([^)#]+)", md.read_text(encoding="utf-8")):
                self.assertTrue((md.parent / rel).exists(), f"{md.name}: {rel}")

    def test_native_routing_and_timing(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        guide = (SKILL / "references/visual-cases.md").read_text(encoding="utf-8")
        for token in ["explainer-video", "huashu-motion", "lemo-opuscar", "mg-styles-15",
                      "resolveScene", "clip-spec", "TREATMENT.md", "window.render(t)",
                      "window.renderAt(t)", "许可"]:
            self.assertIn(token, guide)
        for rule in ["五种破法", "1.5s", "禁止创造库外风格"]:
            self.assertNotIn(rule, text)
        self.assertIn("连续区间", guide)


if __name__ == "__main__":
    unittest.main(verbosity=2)
