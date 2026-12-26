import base64
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/todo-video-editor/scripts"))
import art_direction as art

LIB = ROOT.parent / "todo-product-studio/backend/art-direction-library/visual-cases"


class CasePreparationTests(unittest.TestCase):
    def test_lemo_treatment_and_untrusted_paths(self):
        pkg = {"engine": "lemo-opuscar", "spec": {"cardId": "lemo-swiss-motion", "sourcePath": "styles/swiss-motion/STYLE.md"},
               "native": {name: "YQ==" for name in ("SKILL.md", "LICENSE", "STYLE.md", "core/lib.js", "technique/DEMO.md")}}
        with tempfile.TemporaryDirectory() as folder:
            result = art.prepare(pkg, folder, "16:9")
            self.assertNotIn("reference", result)
            self.assertTrue(Path(result["style"]).is_file())
            guide = json.loads(Path(result["guide"]).read_text())
            self.assertNotIn("aesthetic", guide["spec"])
            self.assertNotIn("grammar", guide["spec"])
            self.assertIn("window.render(t)", Path(result["editable"]).read_text())
            with self.assertRaises(FileNotFoundError):
                art.native.technique(folder, "lemo-swiss-motion")
            (Path(folder) / "TREATMENT.md").write_text("a story")
            files = art.native.technique(folder, "lemo-swiss-motion")
            self.assertTrue(Path(files["read"]).is_file())
        with tempfile.TemporaryDirectory() as folder:
            for path in ("../file", "shared/../file", "C:/file", "shared/a:b"):
                pkg["files"] = {path: ""}
                with self.assertRaisesRegex(RuntimeError, "路径"):
                    art.prepare(pkg, folder, "16:9")
            self.assertFalse(list(Path(folder).iterdir()))

    def test_isolated_reference_and_no_overwrite(self):
        pkg = {"spec": {"cardId": "example"}, "engine": "explainer-video",
               "native": {"SKILL.md": "YQ==", "LICENSE": "YQ==", "STYLE.md": "YQ=="}, "component": {"html":
               '<html><script type="module">import {ExplainerStage} from "/core/runtime/stage.js";'
               'new ExplainerStage({duration:24})</script></html>'}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ref = root / "ref"
            ref.mkdir()
            project = root / "project"
            with self.assertRaisesRegex(RuntimeError, "缺少组件依赖"):
                art.prepare(pkg, project, "16:9")
            pkg["files"] = {"explainer/" + name: base64.b64encode(b"module").decode()
                            for name in ("bridge.js", "runtime/stage.js")}
            with patch.object(art, "SETTINGS_FILE", root / "providers.json"), patch.object(art.tempfile, "mkdtemp", return_value=str(ref)):
                result = art.prepare(pkg, project, "16:9")
            scene = Path(result["editable"])
            scene.write_text("edited")
            self.assertIn("./explainer/bridge.js", (ref / "scene.html").read_text())
            self.assertFalse((project / "film.html").exists())
            with self.assertRaisesRegex(RuntimeError, "保留已有"):
                art.prepare(pkg, project, "16:9")
            self.assertEqual(scene.read_text(), "edited")

    @unittest.skipUnless(LIB.is_dir(), "requires backend case library")
    def test_real_case_entrypoints(self):
        files = {p.relative_to(LIB).as_posix(): p.read_bytes()
                 for engine in ("shared", "explainer")
                 for p in (LIB / engine).rglob("*") if p.is_file()}
        pages = list(LIB.glob("cases/*/demo/index.html"))
        self.assertGreaterEqual(len(pages), 145)
        for page in pages:
            with self.subTest(case=page.parents[1].name):
                html = page.read_text(encoding="utf8")
                name = page.parents[1].name
                files = {k:v for k,v in files.items() if not k.startswith("assets/")}
                if name.startswith("huashu-"):
                    base = LIB.parent / "native/huashu-motion"
                    docs = {f.relative_to(base / "cases" / name).as_posix():f.read_bytes()
                            for f in (base / "cases" / name).rglob("*") if f.is_file()}
                    for font in json.loads(docs.get("fonts.json", "[]")):
                        docs["fonts/"+font] = (base / "fonts" / font).read_bytes()
                    html = art.native.huashu_scene(html, docs, files)
                engine, scene, film = art.adapt(html, "16:9", files)
                self.assertIn("scene.html#t=0,", film)
                if engine == "explainer":
                    self.assertNotIn("/core/runtime/", scene)
                    self.assertNotIn("/node_modules/three/", scene)
                if "shared/clip/clip.js" in html:
                    _, portrait, _ = art.adapt(html, "9:16", files)
                    self.assertIn('data-width="1080"', portrait)
                    self.assertNotIn("CLIP.systemFonts=true", portrait)
                    self.assertIn("CLIP.mount(", portrait)
                    self.assertIn("window.DUR = timeline.duration()", portrait)
                    self.assertTrue(any(name.endswith(".woff") for name in files))
