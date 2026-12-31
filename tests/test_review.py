"""Offline timeline, review-frame and installer regression tests."""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/todo-video-editor/scripts"))
import preview
import service
import review


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.d = Path(temp.name)

    def film(self, body):
        (self.d / "film.html").write_text(body, encoding="utf-8")

    def points(self, data):
        (self.d / "review-times.json").write_text(json.dumps(data))

    def test_tracks_trim_speed_and_hidden(self):
        self.film("""
        <section hidden><video src="missing.mp4"></video></section>
        <section muted><img id="title" src="a.png#t=0,2" at="1"></section>
        <section><video id="v" src="v.mp4#t=2,10" speed="2" reverse></video>
        <iframe src="page.html#t=1,4" at="4" speed="0.5"></iframe></section>
        <section><audio src="a.mp3"></audio><!-- <img src="broken"> --></section>""")
        shots = preview.parse_shot_intervals(self.d)
        self.assertEqual([(s["id"], s["start"], s["end"]) for s in shots],
                         [("v", 0, 4), ("title", 1, 3), ("s3", 4, 10)])

    def test_local_video_open_trim_and_probe_cache(self):
        self.film('<section><video src="a.mp4"></video>'
                  '<video src="a.mp4#t=2" at="6"></video></section>')
        with patch.object(review, "video_duration", return_value=6) as probe:
            self.assertEqual([s["end"] for s in preview.parse_shot_intervals(self.d)], [6, 10])
            probe.assert_called_once_with(self.d / "a.mp4")

    def test_review_times_relative_to_playback(self):
        self.film('<section><video id="v" at="4" speed="2" src="v.mp4#t=2,12"></video></section>')
        self.points({"v": [2.8, 1.2, 2.8]})
        shots = preview.parse_shot_intervals(self.d)
        self.assertEqual([s["time"] for s in preview.expanded_sample_times(shots)], ["5.2", "6.8"])
        self.assertEqual(len(preview.strict_sample_times(shots)), 5)
        for bad in ({"v": [5]}, {"v": [True]}, {"x": [0]}, {"v": []}, {"v": [-1]}):
            self.points(bad)
            with self.assertRaises(ValueError):
                preview.parse_shot_intervals(self.d)

    def test_tiny_clips_stay_inside(self):
        shots = [dict(id="v", start=2.001, end=2.004)]
        samples = preview.strict_sample_times(shots)
        self.assertTrue(all(2.001 <= float(s["time"]) < 2.004 for s in samples))

    def test_fast_works_without_intervals_and_no_partial_success(self):
        self.film('<section><img src="a.png#t=0,2"><iframe src="x.html"></iframe></section>')
        (self.d / "img.png").write_bytes(b"fixture")
        with patch.object(preview, "run", return_value=(0, "→ img.png")) as run, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(preview.cmd_look(self.d), 2)
            self.assertEqual(preview.cmd_look(self.d, strict=True), 2)
            self.assertEqual(preview.cmd_look(self.d, fast=True), 0)
            run.assert_called_once()

    def test_full_size_composite_points(self):
        self.film('<section><img id="a" src="image.png#t=0,5"></section>')
        self.points({"a": [1, 3]})
        (self.d / "img.png").write_bytes(b"fixture")
        with patch.object(preview, "run", return_value=(0, "→ img.png")) as run, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(preview.cmd_look(self.d), 0)
            self.assertEqual([c.args[0][2:] for c in run.call_args_list], [[], ["1"], ["3"]])
            self.assertEqual(len(list((self.d / "look-graded").glob("frame*"))), 2)

    def test_scoped_doctor_does_not_copy_other_hosts(self):
        with patch.dict(os.environ, TODO_VIDEO_EDITOR_SINGLE_INSTALL="1"), \
                patch.object(service.shutil, "copytree") as copy:
            service.fix_skill_installs()
            copy.assert_not_called()
            self.assertEqual(service.check_skill_installs(), [])

    def test_invalid_and_invisible_clips(self):
        for bad in ('<video src="test.mp4#t=1,1"></video>',
                    '<iframe speed="0" src="test.html#t=0,2"></iframe>',
                    '<img hidden src="foo.png#t=0,1">',
                    '<img id="dup" src="a#t=0,1"><img id="dup" at="1" src="b#t=0,1">'):
            self.film("<section>" + bad + "</section>")
            with self.assertRaises(ValueError):
                preview.parse_shot_intervals(self.d)

    def test_guides_are_linked_and_packaged(self):
        root = ROOT / "skills/todo-video-editor"
        skill = (root / "SKILL.md").read_text(encoding="utf-8")
        for name in ["runtime", "media", "preview", "art-direction-service"]:
            path = f"references/{name}.md"
            self.assertIn(path, skill)
            self.assertTrue((root / path).is_file())

    @unittest.skipUnless(shutil.which("node"), "needs Node")
    def test_agents_only_and_python_entry(self):
        env = dict(os.environ, USERPROFILE=str(self.d), HOME=str(self.d),
                   OPENFILM_PROJECTS=str(self.d), TODO_VIDEO_EDITOR_AUTO_UPDATE="0",
                   TODO_VIDEO_EDITOR_PYTHON=sys.executable)
        def node(file, *args):
            return subprocess.run(["node", str(file), *args], cwd=self.d, env=env, timeout=30,
                                  capture_output=True, encoding="utf-8")
        cli = ROOT / "bin/cli.mjs"
        self.assertNotEqual(node(cli, "install", "--target", "unknown").returncode, 0)
        result = node(cli, "install", "--target", "agents", "--no-fix")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.d / ".workbuddy").exists())
        scripts = self.d / ".agents/skills/todo-video-editor/scripts"
        result = node(scripts / "python.mjs", "preview", "projects", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["total"], 0)
        version = json.loads((ROOT / "package.json").read_text())["version"]
        self.assertIn("(" + version + ")", node(cli, "check", "--target", "agents").stdout)

