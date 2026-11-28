import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

from workshop import cache, net


class CacheTest(unittest.TestCase):
    def test_roundtrip_and_merge(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_dir = cache.CACHE_DIR
            cache.CACHE_DIR = Path(tmp) / ".cache"
            try:
                cache.save("108600", [{"id": "1", "title": "A", "subs": 5}])
                cache.save("108600", [{"id": "1", "title": "A2", "subs": 7},
                                      {"id": "2", "title": "B", "subs": 3}])
                data = cache.load("108600")
                self.assertEqual([r["id"] for r in data], ["1", "2"])
                self.assertEqual(data[0]["title"], "A2")
                self.assertEqual(data[0]["subs"], 7)
                self.assertTrue((Path(tmp) / ".cache" / "appid-108600.json").exists())
            finally:
                cache.CACHE_DIR = old_dir

    def test_missing_cache_is_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_dir = cache.CACHE_DIR
            cache.CACHE_DIR = Path(tmp) / ".cache"
            try:
                self.assertEqual(cache.load("413150"), [])
            finally:
                cache.CACHE_DIR = old_dir


class RetryTest(unittest.TestCase):
    def test_retries_then_reports_clearly(self):
        calls = []

        def boom(*_a, **_k):
            calls.append(1)
            raise urllib.error.URLError("connection reset")

        with mock.patch("urllib.request.urlopen", boom), \
             mock.patch("time.sleep", lambda _s: None):
            with self.assertRaises(net.NetError) as ctx:
                net.fetch("https://example.invalid/x", what="测试地址")
        self.assertEqual(len(calls), net.MAX_RETRIES)
        msg = str(ctx.exception)
        self.assertIn("测试地址", msg)
        self.assertIn(f"已试 {net.MAX_RETRIES} 次", msg)
        self.assertIn("connection reset", msg)

    def test_no_retry_on_404(self):
        calls = []

        def boom(*_a, **_k):
            calls.append(1)
            raise urllib.error.HTTPError("u", 404, "Not Found", {}, None)

        with mock.patch("urllib.request.urlopen", boom), \
             mock.patch("time.sleep", lambda _s: None):
            with self.assertRaises(net.NetError):
                net.fetch("https://example.invalid/y")
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
