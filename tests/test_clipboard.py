import unittest

from workshop import clipboard, config, hotkey_view

LINK = "https://steamcommunity.com/sharedfiles/filedetails/?id=2313387159"
LINK2 = "https://steamcommunity.com/sharedfiles/filedetails/?id=2945221351"
WS_LINK = "https://steamcommunity.com/workshop/filedetails/?id=3423660713"


class ExtractIdTest(unittest.TestCase):
    def test_plain_link(self):
        self.assertEqual(clipboard.extract_workshop_id(LINK), "2313387159")

    def test_workshop_variant(self):
        self.assertEqual(clipboard.extract_workshop_id(WS_LINK), "3423660713")

    def test_link_inside_long_text(self):
        text = ("看这个模组\n订阅量很高\n" + LINK + "\n装之前先看前置")
        self.assertEqual(clipboard.extract_workshop_id(text), "2313387159")

    def test_extra_query_params(self):
        url = "https://steamcommunity.com/sharedfiles/filedetails/?searchtext=x&id=2313387159&l=schinese"
        self.assertEqual(clipboard.extract_workshop_id(url), "2313387159")

    def test_no_scheme_still_works(self):
        self.assertEqual(clipboard.extract_workshop_id("steamcommunity.com/sharedfiles/filedetails/?id=2313387159"),
                         "2313387159")

    def test_unrelated_text_is_ignored(self):
        for text in ("随便一段中文", "https://example.com/?id=12345678", "", None,
                     "12345678", "https://steamcommunity.com/workshop/"):
            self.assertIsNone(clipboard.extract_workshop_id(text), text)


class ThrottleTest(unittest.TestCase):
    def test_same_id_within_window_fires_once(self):
        th = clipboard.Throttle(600)
        self.assertTrue(th.should_fire("1", now=0))
        self.assertFalse(th.should_fire("1", now=599))
        self.assertTrue(th.should_fire("1", now=600))

    def test_different_ids_are_independent(self):
        th = clipboard.Throttle(600)
        self.assertTrue(th.should_fire("1", now=0))
        self.assertTrue(th.should_fire("2", now=1))

    def test_remaining_counts_down(self):
        th = clipboard.Throttle(600)
        th.should_fire("1", now=100)
        self.assertAlmostEqual(th.remaining("1", now=400), 300)
        self.assertAlmostEqual(th.remaining("1", now=800), 0)


class WatcherTest(unittest.TestCase):
    """不需要真剪贴板：reader 是注入的，poll_once 直接跑一轮。"""

    def make(self, feed, interval=0.2):
        fired = []
        texts = list(feed)
        reader = lambda: texts.pop(0) if texts else ""
        watcher = clipboard.ClipboardWatcher(fired.append, interval=interval,
                                            reader=reader)
        return watcher, fired

    def test_fires_on_plain_link(self):
        watcher, fired = self.make([LINK])
        self.assertEqual(watcher.poll_once(), "2313387159")
        self.assertEqual(fired, ["2313387159"])

    def test_fires_on_long_text_with_link(self):
        watcher, fired = self.make(["一大段说明……\n" + LINK + "\n结尾"])
        self.assertEqual(watcher.poll_once(), "2313387159")
        self.assertEqual(fired, ["2313387159"])

    def test_unrelated_text_never_fires(self):
        watcher, fired = self.make(["这段没有链接", "12345678", ""])
        for _ in range(3):
            self.assertIsNone(watcher.poll_once())
        self.assertEqual(fired, [])

    def test_unchanged_clipboard_is_not_rechecked(self):
        watcher, fired = self.make([LINK, LINK])
        self.assertEqual(watcher.poll_once(), "2313387159")
        self.assertIsNone(watcher.poll_once())      # 内容没变，连解析都不做
        self.assertEqual(fired, ["2313387159"])

    def test_same_id_after_other_content_is_throttled(self):
        watcher, fired = self.make([LINK, "别的东西", LINK])
        watcher.poll_once()
        watcher.poll_once()
        self.assertIsNone(watcher.poll_once())      # 10 分钟内同一 ID 不再弹
        self.assertEqual(fired, ["2313387159"])

    def test_new_id_still_fires(self):
        watcher, fired = self.make([LINK, "别的东西", LINK2])
        watcher.poll_once()
        watcher.poll_once()
        self.assertEqual(watcher.poll_once(), "2945221351")
        self.assertEqual(fired, ["2313387159", "2945221351"])

    def test_reader_exception_does_not_kill_watcher(self):
        def boom():
            raise OSError("剪贴板被占用")
        watcher = clipboard.ClipboardWatcher(lambda _pid: None, reader=boom)
        self.assertIsNone(watcher.poll_once())

    def test_callback_exception_is_swallowed(self):
        def boom(_pid):
            raise RuntimeError("界面还没准备好")
        watcher = clipboard.ClipboardWatcher(boom, reader=lambda: LINK)
        self.assertIsNone(watcher.poll_once())


class ClipboardConfigTest(unittest.TestCase):
    def test_defaults_on(self):
        cfg = config.load_config("Z:/definitely/not/here/config.json")
        self.assertTrue(cfg["clipboard"])
        self.assertEqual(cfg["clipboard_dedupe_seconds"], 600)
        self.assertEqual(cfg["clipboard_poll_ms"], 300)

    def test_off_switch_and_clamping(self):
        cfg = config._clean({"clipboard": False, "clipboard_poll_ms": 5,
                             "clipboard_dedupe_seconds": 999999})
        self.assertFalse(cfg["clipboard"])
        self.assertEqual(cfg["clipboard_poll_ms"], 100)
        self.assertEqual(cfg["clipboard_dedupe_seconds"], 86400)


class ClipboardRenderTest(unittest.TestCase):
    def test_source_line_and_translation_blocks(self):
        rec = {"id": "2313387159", "title": "Better Sorting", "tags": ["Interface"],
               "subs": 3300000, "updated": 1789000000}
        info = {"title": "Better Sorting", "verdict": "必装", "subs": 3300000,
                "updated": 1789000000, "lines": ["①这是什么", "②改了", "③值不值得装"],
                "reasons": ["订阅 3,300,000（高）"], "incompatible": [], "required_ids": []}
        trans = {"model": "deepseek-chat", "cached": True, "calls": 0, "skipped": "",
                 "blocks": [{"src": "Adds sorting.", "zh": "新增排序功能。"}]}
        parts = hotkey_view.render_result(rec, info, None, trans=trans, source="clipboard")
        text = "".join(t for t, _ in parts)
        self.assertIn("已从剪贴板识别：Better Sorting", text)
        self.assertIn("[1] 新增排序功能。", text)
        self.assertIn("命中缓存", text)
        self.assertIn(("必装\n", "必装"), parts)
        self.assertIn("python -m workshop show 2313387159", text)

    def test_no_translation_falls_back_to_three_lines(self):
        rec = {"id": "1", "title": "T", "tags": [], "subs": 10, "updated": 0}
        info = {"title": "T", "verdict": "看口味", "subs": 10, "updated": 0,
                "lines": ["l1", "l2", "l3"]}
        text = "".join(t for t, _ in hotkey_view.render_result(rec, info))
        self.assertIn("l1", text)
        self.assertIn("看口味", text)
