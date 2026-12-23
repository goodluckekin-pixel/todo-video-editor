"""Offline checks for visual evidence, retrieval and optional reusable modules."""
import hashlib
import json
from pathlib import Path
import sys
import unittest

SKILL = Path(__file__).resolve().parents[1]/"skills"/"todo-video-editor"
sys.path.insert(0, str(SKILL/"scripts"))
import search_cases as cases


class ReferenceTests(unittest.TestCase):
    def test_index_coverage(self):
        ids = {i["id"] for i in json.loads((cases.VISUAL/"INDEX.json").read_text(encoding="utf-8"))["cases"]}
        entries = json.loads(cases.FACETS.read_text(encoding="utf-8"))
        self.assertEqual({i["id"] for i in entries}, ids)
        self.assertEqual(len(entries), len(ids))
        for row in entries:
            for field in ("art", "tech", "expression"):
                self.assertIsInstance(row[field], dict)

    def test_queries_and_evidence(self):
        for term, facet in (("空间缩放","expression"),("剪纸","art"),("跑步","tech")):
            found = cases.search(term, facet)
            self.assertTrue(1 <= len(found) <= 3)
            for entry in found:
                self.assertTrue(entry["clues"])
                self.assertTrue(Path(entry["code"]).is_file())
        self.assertEqual(cases.search("跑步","tech",1)[0]["id"],"fern-3d-crime-room")
        self.assertEqual(cases.search("zzyy-no-such-thing"),[])
        self.assertEqual(cases.search("nation-animated-chronicle")[0]["id"],"nation-animated-chronicle")

    def test_topic_shortlist(self):
        for query in ("微信消息跨洋", "一条微信消息如何跨越大洋到达另一个国家", "海底光缆 地球"):
            first = cases.search(query, limit=8)[0]
            self.assertEqual(first["id"], "3d-globe-network")
            self.assertIn("题材线索", first["clues"])
        self.assertFalse(cases.search("微信消息跨洋", "tech"))
        self.assertFalse(cases.search("关于旮旯龘龘的视频"))
        self.assertGreater(len(cases.search("绘本 剪纸 光影", limit=8)), 3)

    def test_genre_and_topic(self):
        self.assertTrue(cases.search("科普"))
        for query in ("科普 跨洋通信", "科普 光缆剖面", "微信消息跨洋科普视频"):
            best = cases.search(query)[0]
            self.assertEqual(best["id"], "3d-globe-network")
            self.assertEqual(best["clues"]["用途标签"], "科普")
        self.assertIn("飞机", cases.search("科普 飞机")[0]["clues"]["题材线索"])

    def test_real_frames_and_attribution(self):
        for item in json.loads((cases.VISUAL/"INDEX.json").read_text(encoding="utf-8"))["cases"]:
            name = item["id"]
            base = cases.VISUAL/"previews"
            meta = json.loads((base/(name+".json")).read_text())
            code = (SKILL/item["codePath"]).read_text(encoding="utf-8")
            self.assertEqual(meta["sha256"], hashlib.sha256(code.encode()).hexdigest(),name)
            if item["thirdPartyAssets"]:
                self.assertFalse(list(base.glob(name+".*webp")))
                self.assertEqual(meta["status"],"local-only",name)
                continue
            self.assertEqual(meta["status"],"sampled",name)
            self.assertEqual(len(meta["frames"]),8)
            for suffix in (".webp",".sheet.webp"):
                data=(base/(name+suffix)).read_bytes()
                self.assertEqual(data[8:12],b"WEBP",name)
                self.assertEqual(int.from_bytes(data[4:8],"little")+8,len(data))
        self.assertTrue((SKILL/"animation-library/pose.mjs").is_file())
        for guide in ["animation-library","visual-review"]:
            self.assertIn("references/"+guide+".md", (SKILL/"SKILL.md").read_text(encoding="utf-8"))
            self.assertTrue((SKILL/"references"/(guide+".md")).exists())

