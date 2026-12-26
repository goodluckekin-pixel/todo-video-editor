"""Offline regression tests: no actual OpenFilm, network, login, or media charges."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "todo-video-editor"
SCRIPTS = SKILL / "scripts"
sys.path.insert(0, str(SCRIPTS))
import service
import runtime_download
import update_check
import preview


def cli(script, *args, env=None):
    run_env = dict(os.environ, TODO_VIDEO_EDITOR_AUTO_UPDATE="0")
    if env:
        run_env.update(env)
    return subprocess.run([sys.executable, str(SCRIPTS / script), *args],
                          env=run_env, capture_output=True, text=True, encoding="utf-8",
                          timeout=15)


class ReleaseTests(unittest.TestCase):
    def test_all_projects_and_legacy_limit(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for i in range(25):
                project = root / f"项目-{i:02d}"
                project.mkdir()
                film = project / "film.html"
                film.write_text("<section></section>")
                os.utime(film, (1_800_000_000 + i, 1_800_000_000 + i))
            (root / "not-a-project").mkdir()
            env = dict(os.environ, OPENFILM_PROJECTS=temp)
            proc = cli("preview.py", "projects", "--all", "--json", env=env)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(data["total"], 25)
            self.assertEqual(data["returned"], 25)
            self.assertEqual(data["projects"][0]["name"], "项目-24")
            self.assertEqual(data["projects"][0]["index"], 1)
            self.assertEqual(len({p["path"] for p in data["projects"]}), 25)
            self.assertEqual(json.loads(cli("preview.py", "projects", "--json", env=env).stdout)["returned"], 20)
            self.assertEqual(json.loads(cli("preview.py", "projects", "3", "--json", env=env).stdout)["returned"], 3)
            self.assertNotEqual(cli("preview.py", "projects", "-1", env=env).returncode, 0)
            self.assertNotEqual(cli("preview.py", "projects", "--all", "3", env=env).returncode, 0)

    def test_empty_projects(self):
        with tempfile.TemporaryDirectory() as temp:
            env = dict(os.environ, OPENFILM_PROJECTS=temp)
            data = json.loads(cli("preview.py", "projects", "--all", "--json", env=env).stdout)
            self.assertEqual(data["projects"], [])
            self.assertEqual(data["total"], 0)

    def make_package(self, base):
        root = base / "node_modules/openfilm"
        (root / "bin").mkdir(parents=True)
        (root / "package.json").write_text(json.dumps({"name": "openfilm", "version": "9.8.7"}))
        (root / "bin/openfilm.mjs").write_text("throw Error('Do not invoke Node for bundled guides');")
        for kind in ("film", "media", "cut"):
            guide = root / f"plugins/{kind}/skills/{kind}/SKILL.md"
            guide.parent.mkdir(parents=True)
            guide.write_text(f"# Official local {kind}\nFull guide fixture.", encoding="utf-8")
        return root

    def test_guides_from_installed_launcher_no_subprocess(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = self.make_package(base)
            shim = base / "openfilm"
            shim.write_text(f'#!/bin/sh\nexec node "{root / "bin/openfilm.mjs"}" "$@"\n')
            with patch.object(service, "OPENFILM", str(shim)), patch.dict(os.environ, {"OPENFILM_PACKAGE_DIR": ""}), \
                    patch.object(service, "run_command", side_effect=AssertionError("unexpected subprocess")), \
                    patch.object(service.urllib.request, "urlopen", side_effect=AssertionError("unexpected network")):
                for kind in ("film", "media", "cut"):
                    out, err = io.StringIO(), io.StringIO()
                    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                        self.assertEqual(service.cmd_skill([kind]), 0)
                    self.assertIn(f"Official local {kind}", out.getvalue())
                    self.assertIn("Full guide fixture.", out.getvalue())
                    self.assertIn("9.8.7", err.getvalue())

    def test_guides_from_cmd_shim_with_openfilm_mjs_var(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = self.make_package(base)
            shim = base / "openfilm.cmd"
            shim.write_text(
                '@echo off\n'
                f'set "OPENFILM_MJS={root / "bin/openfilm.mjs"}"\n'
                'node "%OPENFILM_MJS%" %*\n',
                encoding="utf-8",
            )
            with patch.object(service, "OPENFILM", str(shim)), patch.dict(os.environ, {"OPENFILM_PACKAGE_DIR": ""}), \
                    patch.object(service, "run_command", side_effect=AssertionError("unexpected subprocess")), \
                    patch.object(service.urllib.request, "urlopen", side_effect=AssertionError("unexpected network")):
                out, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    self.assertEqual(service.cmd_skill(["film"]), 0)
                self.assertIn("Official local film", out.getvalue())
                self.assertIn("9.8.7", err.getvalue())

    def test_local_package_override_and_missing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = self.make_package(Path(temp))
            env = dict(os.environ, OPENFILM_PACKAGE_DIR=str(root))
            self.assertEqual(cli("service.py", "skill", "film", env=env).returncode, 0)
            env["OPENFILM_PACKAGE_DIR"] = str(root / "missing")
            proc = cli("service.py", "skill", "film", env=env)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("not a valid OpenFilm package", proc.stderr)
            self.assertNotEqual(cli("service.py", "skill", "random", env=env).returncode, 0)

    def test_strict_look_shot_intervals_and_samples(self):
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp) / "film.html").write_text(
                '<section>\n'
                '<iframe id="s1" src="s1.html#t=0,4.5" at="0"></iframe>\n'
                '<iframe id="s2" src="s2.html#t=0,3.0" at="4.5"></iframe>\n'
                '</section>\n',
                encoding="utf-8",
            )
            shots = preview.parse_shot_intervals(temp)
            self.assertEqual([s["id"] for s in shots], ["s1", "s2"])
            self.assertAlmostEqual(shots[0]["start"], 0.0)
            self.assertAlmostEqual(shots[0]["end"], 4.5)
            self.assertAlmostEqual(shots[1]["start"], 4.5)
            self.assertAlmostEqual(shots[1]["end"], 7.5)
            samples = preview.strict_sample_times(shots)
            self.assertEqual(len(samples), 8)
            self.assertEqual([s["key"] for s in samples[:4]],
                             ["start", "mid", "expanded", "end"])
            for shot in shots:
                own = [s for s in samples if s["shot_id"] == shot["id"]]
                self.assertTrue(all(shot["start"] <= s["t"] <= shot["end"] for s in own))
                self.assertEqual(len({s["key"] for s in own}), 4)

    def test_graded_look_one_expanded_frame_per_shot(self):
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp) / "film.html").write_text(
                '<section>\n'
                '<iframe id="s1" src="s1.html#t=0,4.5" at="0"></iframe>\n'
                '<iframe id="s2" src="s2.html#t=0,3.0" at="4.5"></iframe>\n'
                '</section>\n',
                encoding="utf-8",
            )
            shots = preview.parse_shot_intervals(temp)
            samples = preview.expanded_sample_times(shots)
            self.assertEqual(len(samples), 2)
            self.assertEqual([s["key"] for s in samples], ["expanded", "expanded"])
            for shot, sample in zip(shots, samples):
                self.assertEqual(sample["shot_id"], shot["id"])
                own_expanded = [s for s in preview.strict_sample_times([shot])
                                if s["key"] == "expanded"][0]
                self.assertAlmostEqual(sample["t"], own_expanded["t"])
                self.assertTrue(shot["start"] <= sample["t"] <= shot["end"])

    def test_runtime_hash_and_cache(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source, dest = root / "source.zip", root / "cache.zip"
            source.write_bytes(b"fixture")
            expected = hashlib.sha256(b"fixture").hexdigest()
            self.assertEqual(runtime_download.verified_download(source, dest, expected), dest)
            self.assertEqual(dest.read_bytes(), b"fixture")
            self.assertEqual(runtime_download.verified_download(root / "not-needed.zip", dest, expected), dest)
            with self.assertRaises(ValueError):
                runtime_download.verified_download(source, dest, "0" * 64)
            self.assertEqual(dest.read_bytes(), b"fixture")  # invalid download was never installed

    def test_ffmpeg_custom_local_archive_and_cache(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "custom.zip"
            source.write_bytes(b"verified archive fixture")
            expected = hashlib.sha256(source.read_bytes()).hexdigest()
            with patch.object(service, "RUNTIME_CACHE", root / "cache"), \
                    patch.dict(os.environ, {"TODO_VIDEO_EDITOR_FFMPEG_URL": str(source),
                                            "TODO_VIDEO_EDITOR_FFMPEG_SHA256": expected}), \
                    patch.object(service, "remote_checksum", side_effect=AssertionError("network not allowed")):
                archive = service.obtain_ffmpeg_archive()
                self.assertEqual(archive.read_bytes(), source.read_bytes())
                self.assertEqual(archive.with_suffix(".zip.sha256").read_text().strip(), expected)
                with patch.dict(os.environ, {"TODO_VIDEO_EDITOR_FFMPEG_URL": ""}):
                    self.assertEqual(service.obtain_ffmpeg_archive(), archive)

    def test_ffmpeg_mirror_failure_falls_back(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with patch.object(service, "RUNTIME_CACHE", root), \
                    patch.dict(os.environ, {"TODO_VIDEO_EDITOR_FFMPEG_URL": "https://mirror.invalid/file.zip",
                                            "TODO_VIDEO_EDITOR_FFMPEG_SHA256": "a" * 64}), \
                    patch.object(service, "remote_checksum", return_value="b" * 64) as checksum:
                calls = []
                def get(source, dest, expected):
                    calls.append((source, expected))
                    if source != service.FFMPEG_OFFICIAL:
                        raise TimeoutError("simulated mirror unavailable")
                    dest.write_bytes(b"fixture")
                    return dest
                with patch.object(service, "verified_download", side_effect=get):
                    self.assertTrue(service.obtain_ffmpeg_archive().is_file())
                self.assertEqual([x[0] for x in calls], ["https://mirror.invalid/file.zip", service.FFMPEG_OFFICIAL])
                checksum.assert_called_once_with(service.FFMPEG_OFFICIAL + ".sha256")

    def test_node_mirror_failure_falls_back(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            tag = "v22.18.0"
            fixture = root / ("node-" + tag + "-win-x64.zip")
            with zipfile.ZipFile(fixture, "w") as z:
                z.writestr(f"node-{tag}-win-x64/node.exe", b"fixture")
            expected = hashlib.sha256(fixture.read_bytes()).hexdigest()
            calls = []
            def metadata(url, timeout):
                calls.append(url)
                if "npmmirror" in url:
                    raise TimeoutError("mirror unavailable")
                return [{"lts": "test", "version": tag}]
            fake_os = SimpleNamespace(name="nt", environ={})
            with patch.object(service, "os", fake_os), \
                    patch.object(service, "RUNTIME_DIR", root / "runtime"), \
                    patch.object(service, "RUNTIME_CACHE", root / "cache"), \
                    patch.object(service, "node_version", side_effect=[(None, None), ((22, 18, 0), "node")]), \
                    patch.object(service, "http_json", side_effect=metadata), \
                    patch.object(service, "remote_checksum", return_value=expected), \
                    patch.object(service, "verified_download", side_effect=lambda src, dst, sha: fixture), \
                    patch.object(service, "add_runtime_bin"):
                self.assertTrue(service.fix_node())
            self.assertEqual(calls, ["https://npmmirror.com/mirrors/node/index.json", "https://nodejs.org/dist/index.json"])
            self.assertTrue((root / "runtime/node" / f"node-{tag}-win-x64/node.exe").exists())

    def test_npm_mirror_failure_falls_back(self):
        with patch.object(service, "OPENFILM", "/old"), \
                patch.object(service, "openfilm_path", side_effect=RuntimeError("missing")), \
                patch.object(service, "fix_node", return_value=True), \
                patch.object(service, "run_command", side_effect=[(1, "mirror failure"), (0, "ok")]) as run, \
                patch.object(service, "openfilm_global_bin", return_value=Path("/local/openfilm")), \
                patch.object(service, "write_openfilm_shim", return_value=Path("/local/shim")), \
                patch.dict(os.environ, {"TODO_VIDEO_EDITOR_NPM_REGISTRY": "https://registry.npmmirror.com"}):
            self.assertTrue(service.install_openfilm())
            args = [call.args[0] for call in run.call_args_list]
            registries = [a[a.index("--registry") + 1] for a in args]
            self.assertEqual(registries, ["https://registry.npmmirror.com", "https://registry.npmjs.org"])
            self.assertEqual(service.OPENFILM, str(Path("/local/shim")))

    def test_no_render_without_confirmation(self):
        proc = cli("preview.py", "render", ".")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("disabled by default", proc.stdout)

    @unittest.skipUnless(shutil.which("node"), "Node not installed")
    def test_installer_welcome_and_packaged_references(self):
        with tempfile.TemporaryDirectory() as temp:
            env = dict(os.environ, HOME=temp, USERPROFILE=temp, OPENFILM_HOME=str(Path(temp) / ".openfilm"))
            env.pop("OPENFILM_LIBRARY_SKILLS_DIR", None)
            proc = subprocess.run(["node", str(ROOT / "bin/cli.mjs"), "install", "--no-fix"],
                                  cwd=temp, env=env, capture_output=True, text=True, timeout=15)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("列出我的所有视频项目", proc.stdout)
            for target in (Path(temp) / ".workbuddy/skills/todo-video-editor",
                           Path(temp) / ".openfilm/skills-installed/todo-video-editor"):
                self.assertTrue((target / "references/onboarding.md").is_file())
                self.assertTrue((target / "references/performance.md").is_file())
                self.assertTrue((target / "scripts/runtime_download.py").is_file())
                self.assertTrue((target / "scripts/update_check.py").is_file())

    def test_version_and_references(self):
        expected = "0.5.1"
        self.assertEqual(json.loads((ROOT / "package.json").read_text())["version"], expected)
        manifest = json.loads((ROOT / "version.json").read_text())
        self.assertEqual(manifest["version"], expected)
        self.assertEqual(manifest["package"],
                         f"https://github.com/goodluckekin-pixel/todo-video-editor/archive/refs/tags/v{expected}.zip")
        # Multi-source update: domestic mirror first, GitHub as fallback.
        self.assertIn("packages", manifest)
        self.assertTrue(any("npmmirror.com" in ref for ref in manifest["packages"]))
        self.assertTrue(any("github.com" in ref for ref in manifest["packages"]))
        self.assertIn(f"Current version: **{expected}**", (ROOT / "README.md").read_text(encoding="utf-8"))
        self.assertEqual(json.loads((SKILL / "openfilm.json").read_text())["version"], expected)
        self.assertEqual(service.SKILL_VERSION, expected)
        skill = (SKILL / "SKILL.md").read_text()
        self.assertIn(f'version: "{expected}"', skill)
        for name in ("onboarding", "preview", "runtime", "media", "performance"):
            self.assertIn(f"references/{name}.md", skill)
            self.assertTrue((SKILL / f"references/{name}.md").is_file())

    def test_manifest_candidates_normalization(self):
        self.assertEqual(service.manifest_candidates("https://a/version.json"),
                         ["https://a/version.json"])
        self.assertEqual(service.manifest_candidates(None), [])
        self.assertEqual(
            service.manifest_candidates(["https://a/v.json", "  ", "https://b/v.json", "https://a/v.json"]),
            ["https://a/v.json", "https://b/v.json"],
        )

    def test_load_update_manifest_falls_back_to_second_source(self):
        calls = []
        payload = json.dumps({"name": "todo-video-editor", "version": "9.9.9",
                              "package": "https://x/pkg.zip"})

        def fake_read(location, timeout=30):
            calls.append(location)
            if "github" in location:
                raise OSError("network unreachable")
            return payload

        with patch.object(service, "read_text_location", side_effect=fake_read):
            location, data = service.load_update_manifest(
                ["https://raw.githubusercontent.com/x/version.json", "https://mirror/version.json"],
            )
        self.assertEqual(location, "https://mirror/version.json")
        self.assertEqual(data["version"], "9.9.9")
        self.assertEqual(len(calls), 2)

    def test_load_update_manifest_all_sources_failed(self):
        def fake_read(location, timeout=30):
            raise OSError("down")

        with patch.object(service, "read_text_location", side_effect=fake_read):
            with self.assertRaises(RuntimeError) as ctx:
                service.load_update_manifest(["https://a/v.json", "https://b/v.json"])
        self.assertIn("all update sources failed", str(ctx.exception))

    def test_update_package_candidates_and_fallback(self):
        manifest = {"version": "9.9.9",
                    "package": "https://github.com/x/pkg.zip",
                    "packages": ["https://npmmirror/x.tgz", "https://github.com/x/pkg.zip"]}
        self.assertEqual(service.update_package_candidates(manifest),
                         ["https://npmmirror/x.tgz", "https://github.com/x/pkg.zip"])
        # Legacy single string still works.
        self.assertEqual(service.update_package_candidates({"package": "https://a/pkg.zip"}),
                         ["https://a/pkg.zip"])

        with tempfile.TemporaryDirectory() as temp:
            stage = Path(temp) / "stage"
            good = Path(temp) / "good.zip"
            with zipfile.ZipFile(good, "w") as zf:
                zf.writestr("todo-video-editor-9.9.9/SKILL.md", "version: 9.9.9\n")

            attempts = []

            def fake_download(url, dest):
                attempts.append(url)
                if "npmmirror" in url:
                    raise OSError("mirror down")
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(good, dest)

            with patch.object(service, "RUNTIME_CACHE", Path(temp) / "cache"), \
                    patch.object(service, "download_file", side_effect=fake_download):
                result = service.fetch_update_package(manifest, "https://manifest/v.json", stage)
            self.assertEqual(result, stage)
            self.assertEqual(attempts,
                             ["https://npmmirror/x.tgz", "https://github.com/x/pkg.zip"])
            self.assertTrue((stage / "todo-video-editor-9.9.9" / "SKILL.md").is_file())


if __name__ == "__main__":
    unittest.main(verbosity=2)
