from tests.test_bili_content import FakeAdapter, SAMPLE_BV, router
import json
import unittest
import urllib.error
import zlib
from unittest import mock
from adapters.bilibili import client as C
from adapters.bilibili.capabilities import CAPABILITIES as REG
from adapters.bilibili.capabilities import catalog, content


# ───────────────────────── 视频公开笔记 ─────────────────────────

NOTES_DATA = {"code": 0, "data": {
    "list": [{"cvid": 15160286, "title": "笔记标题", "summary": "笔记摘要",
              "pubtime": 1700000000, "web_url": "https://www.bilibili.com/opus/1",
              "author": {"mid": 2, "name": "UP甲"}, "likes": 12, "has_like": False}],
    "page": {"total": 1, "size": 20, "num": 1},
    "show_public_note": True, "message": "",
}}


class NoteListTest(unittest.TestCase):
    def test_notes_list(self):
        r = router([("/x/note/publish/list/archive", NOTES_DATA)])
        with mock.patch.object(C, "get_json", r):
            out = content._notes(FakeAdapter(), SAMPLE_BV, page=2, page_size=5)
        self.assertEqual(out["platform"], "bilibili")
        self.assertEqual(out["aid"], 123)
        self.assertEqual(out["total"], 1)
        self.assertEqual(out["count"], 1)
        self.assertIn("oid=123", r.calls[-1][0])
        self.assertIn("pn=2", r.calls[-1][0])
        self.assertIn("ps=5", r.calls[-1][0])
        it = out["items"][0]
        self.assertEqual(it["cvid"], 15160286)
        self.assertEqual(it["title"], "笔记标题")
        self.assertEqual(it["author"], "UP甲")
        self.assertEqual(it["published"], "2023-11-15 06:13")
        self.assertEqual(it["url"], "https://www.bilibili.com/opus/1")

    def test_notes_empty(self):
        r = router([("/x/note/publish/list/archive", {"code": 0, "data": {"list": []}})])
        with mock.patch.object(C, "get_json", r):
            out = content._notes(FakeAdapter(), SAMPLE_BV)
        self.assertEqual(out["count"], 0)
        self.assertEqual(out["items"], [])


class NoteTest(unittest.TestCase):
    def test_note_parses_quill(self):
        payload = {"code": 0, "data": {
            "cvid": 15160286, "note_id": 99, "title": "笔记标题", "summary": "摘要",
            "content": json.dumps([{"insert": "第一段"}, {"insert": "\n"},
                                   {"insert": "第二段"}]),
            "tags": [{"id": 1}], "forbid_note_entrance": False,
            "arc": {"oid": 338677252, "title": "视频"},
            "author": {"mid": 2, "name": "UP甲"},
        }}
        r = router([("/x/note/publish/info", payload)])
        with mock.patch.object(C, "get_json", r):
            out = content._note(FakeAdapter(), "cv15160286")
        self.assertEqual(out["cvid"], 15160286)
        self.assertEqual(out["title"], "笔记标题")
        self.assertEqual(out["aid"], 338677252)
        self.assertEqual(out["text"], "第一段\n第二段")
        self.assertIn("cvid=15160286", r.calls[-1][0])

    def test_invalid_cvid_raises_without_request(self):
        with mock.patch.object(C, "get_json") as gj:
            with self.assertRaises(C.BiliError) as cm:
                content._note(FakeAdapter(), "abc")
        self.assertEqual(cm.exception.kind, "not_found")
        gj.assert_not_called()

    def test_empty_raises(self):
        r = router([("/x/note/publish/info", {"code": 0, "data": {}})])
        with mock.patch.object(C, "get_json", r):
            with self.assertRaises(C.BiliError) as cm:
                content._note(FakeAdapter(), "123")
        self.assertEqual(cm.exception.kind, "not_found")


class NoteForbidTest(unittest.TestCase):
    def test_note_forbid(self):
        r = router([("/x/note/is_forbid", {"code": 0, "data": {"forbid_note_entrance": True}})])
        with mock.patch.object(C, "get_json", r):
            out = content._note_forbid(FakeAdapter(), SAMPLE_BV)
        self.assertTrue(out["forbid_note_entrance"])
        self.assertEqual(out["aid"], 123)
        self.assertIn("aid=123", r.calls[-1][0])


if __name__ == "__main__":
    unittest.main()
