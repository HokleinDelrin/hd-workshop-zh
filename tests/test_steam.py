import json
import unittest

from tests import FIXTURES
from workshop import steam


class DetailBatchTest(unittest.TestCase):
    """验证 20 个一批，且失败/缺失的 ID 会被单独报出来。不联网。"""

    def setUp(self):
        self.calls = []
        self._orig = steam.net.post_form_json

        def fake(_url, fields, **_kw):
            self.calls.append(dict(fields))
            n = int(fields["itemcount"])
            details = []
            for i in range(n):
                pid = fields[f"publishedfileids[{i}]"]
                if pid == "9999999901":          # 故意造一个取不到的
                    details.append({"publishedfileid": pid, "result": 9})
                    continue
                details.append({"publishedfileid": pid, "result": 1, "title": f"M{pid}",
                                "consumer_app_id": 108600, "subscriptions": 10,
                                "time_updated": 1700000000})
            return {"response": {"publishedfiledetails": details}}

        steam.net.post_form_json = fake

    def tearDown(self):
        steam.net.post_form_json = self._orig

    def test_batches_of_twenty(self):
        ids = [str(1000000000 + i) for i in range(45)]
        got, missing = steam.fetch_details(ids)
        self.assertEqual([int(c["itemcount"]) for c in self.calls], [20, 20, 5])
        self.assertEqual(len(got), 45)
        self.assertEqual(missing, [])

    def test_missing_ids_reported(self):
        got, missing = steam.fetch_details(["9999999901", "1000000001"])
        self.assertIn("9999999901", missing)
        self.assertEqual(len(got), 1)


class NormalizeTest(unittest.TestCase):
    def test_real_fixture_fields(self):
        payload = json.loads((FIXTURES / "detail_api.json").read_text("utf-8"))
        raw = payload["response"]["publishedfiledetails"][0]
        rec = steam.normalize_detail(raw)
        self.assertEqual(rec["id"], "2392709985")
        self.assertEqual(rec["subs"], 1300561)
        self.assertEqual(rec["appid"], 108600)
        self.assertEqual(rec["tags"], ["Library", "Build 42"])
        self.assertFalse(rec["banned"])
        self.assertEqual(rec["updated"], 1794906112)


class KeyRequirementTest(unittest.TestCase):
    def test_query_without_key_raises(self):
        with self.assertRaises(steam.ApiKeyMissing):
            steam.query_files(108600, "")


if __name__ == "__main__":
    unittest.main()
