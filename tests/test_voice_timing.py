"""Word-level TTS timing board between Chutuhao Gateway and native authoring engines."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "todo-video-editor"
sys.path.insert(0, str(SKILL / "scripts"))
import voice_timing as vt  # noqa: E402
import service  # noqa: E402

WORDS = [
    {"token": "你", "start": 0.0, "end": 0.2},
    {"token": "好", "start": 0.2, "end": 0.45},
    {"token": "。", "start": 0.45, "end": 0.5},
    {"token": "世界", "start": 0.6, "end": 1.0},
]


class WordTimingTests(unittest.TestCase):
    def test_normalize_accepts_gateway_field_names(self):
        rows = vt.normalize_words([
            {"token": "你", "start": 0.0, "duration": 0.2},
            {"text": "好", "start": 0.2, "end": 0.45},
            {"word": "世界", "start": 0.6, "end": 1.0},
            {"token": "bad", "start": 1.0, "end": 0.9},
            {"token": ""},
        ])
        self.assertEqual(len(rows), 3)
        self.assertEqual([r["token"] for r in rows], ["你", "好", "世界"])
        self.assertEqual(rows[0]["end"], 0.2)

    def test_vtt_and_srt_group_sentences(self):
        vtt = vt.to_vtt(WORDS)
        self.assertTrue(vtt.startswith("WEBVTT"))
        self.assertIn("00:00:00.000 --> 00:00:00.500", vtt)
        self.assertIn("你<00:00:00.200>好<00:00:00.450>。", vtt)
        srt = vt.to_srt(WORDS)
        self.assertIn("1\n00:00:00,000 --> 00:00:00,500\n你好。", srt)
        self.assertIn("2\n00:00:00,600 --> 00:00:01,000\n世界", srt)

    def test_explainer_captions_shape(self):
        payload = vt.to_explainer(WORDS, 1.2, "voice-1")
        self.assertEqual(payload["engine"], "chutuhao")
        self.assertEqual(payload["voice"], "voice-1")
        self.assertEqual(payload["duration"], 1.2)
        self.assertEqual(len(payload["cues"]), 2)
        self.assertEqual(payload["words"][0], {"text": "你", "start": 0.0, "end": 0.2})

    def test_huashu_sidecar_and_cues_shape(self):
        sidecar = vt.to_huashu_sidecar(WORDS, 1.2, "voice-1")
        self.assertEqual(sidecar["source"], "chutuhao")
        self.assertEqual(sidecar["duration"], 1.2)
        self.assertEqual(sidecar["words"][0], {"word": "你", "start": 0.0, "end": 0.2})
        cues = vt.to_huashu_cues(WORDS, 1.2, "voice-1", offset=2.0)
        self.assertEqual(cues["words"][0]["start"], 2.0)
        self.assertEqual(cues["offset"], 2.0)

    def test_lemo_words_shape(self):
        single = vt.to_lemo(WORDS)
        self.assertEqual(single["voice"][0], ["你", 0.0, 0.2])
        grouped = vt.to_lemo(WORDS, ["s1", "s2"])
        self.assertEqual(set(grouped), {"s1", "s2"})
        self.assertEqual(len(grouped["s1"]) + len(grouped["s2"]), len(WORDS))

    def test_inject_om_cues_is_idempotent_and_silent(self):
        html = '<html><head></head><body><div id="c"></div></body></html>'
        once = vt.inject_om_cues(html, vt.to_huashu_cues(WORDS, 1.2))
        twice = vt.inject_om_cues(once, vt.to_huashu_cues(WORDS, 1.2))
        self.assertEqual(once, twice)
        self.assertIn('id="om-cues"', once)
        self.assertNotIn("<audio", once)

    def test_project_to_engine_writes_native_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            for engine, expected in [
                ("explainer-video", "captions.json"),
                ("huashu-motion", "assets/voice.words.json"),
                ("lemo-opuscar", "words.json"),
            ]:
                scene = Path(tmp) / "assets/art-direction/card-1/scene.html"
                scene.parent.mkdir(parents=True, exist_ok=True)
                scene.write_text("<html><head></head><body></body></html>", encoding="utf-8")
                written, duration = vt.project_to_engine(
                    WORDS, engine, project=tmp, duration=1.2, voice="voice-1", card_id="card-1")
                self.assertEqual(duration, 1.2)
                target = Path(written[next(iter(written))])
                self.assertTrue(target.is_file())
                authoring = Path(tmp) / "assets" / "art-direction" / "card-1" / "authoring"
                self.assertTrue((authoring / expected).is_file(), engine)
                if engine == "huashu-motion":
                    self.assertIn('id="om-cues"', (authoring.parent / "scene.html").read_text(encoding="utf-8"))

    def test_cli_projects_timing(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "raw.json"
            src.write_text(json.dumps({"words": WORDS, "duration": 1.2, "voice": "v1"}), encoding="utf-8")
            out = vt.main([str(src), "--engine", "huashu-motion", "--project", tmp, "--card-id", "c1"])
            self.assertEqual(out, 0)
            self.assertTrue((Path(tmp) / "assets/art-direction/c1/authoring/assets/voice.words.json").is_file())

    def test_direct_generate_persists_words_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            audio = Path(tmp) / "voice.mp3"
            audio.write_bytes(b"fake-audio")
            original_studio_get = service.studio_get
            original_download = service.download_file
            try:
                service.studio_get = lambda *a, **kw: (
                    {"job_id": "j1"}, None) if a[0] == "/jobs" else (
                    {"status": "done", "results": [{"url": "https://example.invalid/voice.mp3",
                                                     "words": WORDS}]}, None)
                service.download_file = lambda url, dest, timeout=120: Path(dest).write_bytes(b"fake-audio")
                code = service.direct_generate(tmp, "tts", {
                    "input": {"text": "你好。世界", "voice": "v1"},
                    "out": "assets/media/voice.mp3",
                })
            finally:
                service.studio_get = original_studio_get
                service.download_file = original_download
            self.assertEqual(code, 0)
            timing = Path(tmp) / "assets/media/voice.words.json"
            self.assertTrue(timing.is_file())
            payload = json.loads(timing.read_text(encoding="utf-8"))
            self.assertEqual(payload["voice"], "v1")
            self.assertEqual(len(payload["words"]), len(WORDS))
            self.assertGreaterEqual(payload["duration"], 1.0)
            self.assertTrue((Path(tmp) / "assets/media/voice.vtt").is_file())


if __name__ == "__main__":
    unittest.main(verbosity=2)
