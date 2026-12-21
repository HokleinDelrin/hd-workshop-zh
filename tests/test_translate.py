import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from workshop import translate


def fake_transport(calls, mapping=None):
    """把 @@n@@ 逐段翻成「译:原文」，并记录调用次数。mapping 可篡改返回内容。"""
    def _t(payload, key):
        calls.append(payload)
        body = payload["messages"][0]["content"].split("待译段落：", 1)[1]
        parts = [p for p in body.split("@@") if p.strip()]
        text = "\n".join(f"@@{num.strip()}@@\n译:{txt.strip()}"
                         for num, txt in zip(parts[::2], parts[1::2]))
        return mapping(text) if mapping else text
    return _t


class SplitBlocksTest(unittest.TestCase):
    def test_blank_line_separates_paragraphs(self):
        blocks = translate.split_blocks("One.\n\nTwo.\n\n\nThree.")
        self.assertEqual(blocks, ["One.", "Two.", "Three."])

    def test_list_lines_stay_in_one_block(self):
        blocks = translate.split_blocks("Features:\n- a\n- b\n\nNext para")
        self.assertEqual(blocks[0], "Features:\n- a\n- b")
        self.assertEqual(len(blocks), 2)

    def test_empty_text_has_no_blocks(self):
        self.assertEqual(translate.split_blocks("   \n\n "), [])

    def test_single_newline_after_full_stop_starts_new_block(self):
        blocks = translate.split_blocks("Adds a horse.\nAdds a cart.")
        self.assertEqual(blocks, ["Adds a horse.", "Adds a cart."])

    def test_single_newline_mid_sentence_joins(self):
        blocks = translate.split_blocks("This mod adds a\nhorse to the game.")
        self.assertEqual(blocks, ["This mod adds a\nhorse to the game."])

    def test_consecutive_url_lines_group_into_one_block(self):
        blocks = translate.split_blocks("https://a.example/1.png\nhttps://a.example/2.png")
        self.assertEqual(len(blocks), 1)
        self.assertTrue(translate.is_verbatim(blocks[0]))

    def test_url_block_is_verbatim_and_text_block_is_not(self):
        self.assertTrue(translate.is_verbatim("https://i.imgur.com/x.png"))
        self.assertFalse(translate.is_verbatim("Workshop ID: 2313387159"))


class ChunkTest(unittest.TestCase):
    def test_chunks_never_exceed_limit(self):
        blocks = [f"Paragraph {i} " + "x" * 700 for i in range(6)]
        units = translate.build_units(blocks, limit=2000)
        for chunk in translate.pack_units(units, limit=2000):
            self.assertLessEqual(sum(len(units[i][2]) + 1 for i in chunk), 2000)

    def test_one_huge_paragraph_is_split_by_sentence(self):
        para = " ".join(f"Sentence number {i}." for i in range(400))   # 远超 2000
        units = translate.build_units([para], limit=2000)
        self.assertGreater(len(units), 1)
        for _bi, _pi, text in units:
            self.assertLessEqual(len(text), 2000)

    def test_split_paragraph_is_reassembled(self):
        para = " ".join(f"Sentence number {i}." for i in range(400))
        units = translate.build_units([para], limit=2000)
        blocks, missing = translate.assemble(units, {i: units[i][2] for i in range(len(units))})
        self.assertEqual(missing, 0)
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0]["src"], para)
        self.assertEqual(blocks[0]["zh"], para)


class TranslateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_translates_every_paragraph_in_order(self):
        calls = []
        desc = "First line of mod.\n\nSecond para here.\n\nThird one."
        out = translate.translate("1", desc, key="k", cache_dir=self.dir,
                                  transport=fake_transport(calls))
        self.assertEqual(len(out["blocks"]), 3)
        self.assertTrue(out["blocks"][0]["zh"].startswith("译:First line of mod."))
        self.assertTrue(out["blocks"][2]["zh"].startswith("译:Third one."))
        self.assertEqual(out["calls"], 1)
        self.assertFalse(out["cached"])

    def test_second_run_hits_cache_and_spends_nothing(self):
        calls = []
        desc = "Cache me please."
        translate.translate("42", desc, key="k", cache_dir=self.dir, transport=fake_transport(calls))
        again = translate.translate("42", desc, key="", cache_dir=self.dir,
                                    transport=fake_transport(calls))
        self.assertTrue(again["cached"])
        self.assertEqual(again["calls"], 0)
        self.assertEqual(len(calls), 1)

    def test_cache_file_lands_in_translate_cache_dir(self):
        calls = []
        out = translate.translate("7", "Hello there.", key="k", cache_dir=self.dir,
                                  transport=fake_transport(calls))
        path = Path(out["cache_file"])
        self.assertTrue(path.exists())
        payload = json.loads(path.read_text("utf-8"))
        self.assertEqual(payload["blocks"][0]["src"], "Hello there.")

    def test_chinese_source_is_not_sent_to_model(self):
        calls = []
        out = translate.translate("9", "这个模组新增了很多物品，推荐安装。", key="k",
                                  cache_dir=self.dir, transport=fake_transport(calls))
        self.assertEqual(out["skipped"], "already-zh")
        self.assertEqual(out["calls"], 0)
        self.assertEqual(out["blocks"][0]["zh"], out["blocks"][0]["src"])

    def test_long_description_is_split_into_several_requests(self):
        calls = []
        desc = "\n\n".join(f"Paragraph {i} " + "y" * 900 for i in range(5))
        out = translate.translate("8", desc, key="k", cache_dir=self.dir,
                                  transport=fake_transport(calls))
        self.assertGreaterEqual(out["calls"], 3)
        for payload in calls:
            body = payload["messages"][0]["content"].split("待译段落：", 1)[1]
            self.assertLessEqual(len(body), translate.CHUNK_LIMIT + 40)
        self.assertEqual(len(out["blocks"]), 5)

    def test_unmarked_answer_is_retried_not_guessed(self):
        state = {"n": 0}

        def transport(payload, key):
            state["n"] += 1
            if state["n"] == 1:
                return "抱歉，我无法按要求输出。"          # 没标记 → 触发重试
            body = payload["messages"][0]["content"].split("待译段落：", 1)[1]
            return "\n".join(f"@@{n}@@\n译:{t.strip()}"
                             for n, t in zip([1, 2], [body.split("@@")[2], body.split("@@")[4]]))

        out = translate.translate("5", "Alpha.\n\nBeta.", key="k", cache_dir=self.dir,
                                  transport=transport)
        self.assertEqual(state["n"], 2)
        self.assertEqual(len(out["blocks"]), 2)
        self.assertTrue(all(b["zh"].startswith("译:") for b in out["blocks"]))

    def test_missing_translation_is_flagged_never_invented(self):
        def transport(payload, key):
            body = payload["messages"][0]["content"].split("待译段落：", 1)[1]
            if "Drop me." in body and "Keep me." not in body:   # 这一段永远返回空，模拟模型漏段
                return ""
            return f"@@1@@\n译:{body.split('@@')[2].strip()}"

        out = translate.translate("6", "Keep me.\n\nDrop me.", key="k", cache_dir=self.dir,
                                  transport=transport)
        self.assertEqual(out["missing"], 1)
        self.assertIn("没译出来", out["blocks"][1]["zh"])
        self.assertNotIn("Drop me.", out["blocks"][1]["zh"])

    def test_no_key_raises_readable_error(self):
        with mock.patch.object(translate, "find_api_key", return_value=""):
            with self.assertRaises(translate.TranslateError) as caught:
                translate.translate("3", "Needs a key.", key="", cache_dir=self.dir,
                                    transport=fake_transport([]))
        self.assertIn("DEEPSEEK_API_KEY", str(caught.exception))
        self.assertNotIn(".dsh", str(caught.exception))
        self.assertNotIn("credentials", str(caught.exception).lower())

    def test_fenced_output_is_unwrapped(self):
        got = translate.parse_marked("```\n@@1@@\n你好\n```")
        self.assertEqual(got, {1: "你好"})

    def test_key_comes_from_explicit_environment_variable(self):
        with mock.patch.dict(os.environ, {"DEEPSEEK_API_KEY": "  sk-env  "}, clear=False):
            self.assertEqual(translate.find_api_key(), "sk-env")

    def test_ignores_private_credentials_file(self):
        """不再读取 ~/.dsh/.credentials.yaml：环境变量为空时，旧凭据文件也不生效。"""
        fake_home = self.dir / "home"
        creds = fake_home / ".dsh" / ".credentials.yaml"
        creds.parent.mkdir(parents=True, exist_ok=True)
        creds.write_text("refs:\n  DEEPSEEK_API_KEY: sk-from-file\n", "utf-8")
        env = {k: v for k, v in os.environ.items() if k != "DEEPSEEK_API_KEY"}
        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(translate.Path, "home", return_value=fake_home):
            self.assertEqual(translate.find_api_key(), "")
        self.assertFalse(hasattr(translate, "CREDENTIALS"))


class RenderTest(unittest.TestCase):
    def blocks(self):
        return [{"src": "Adds a horse.", "zh": "新增一匹马。"},
                {"src": "Needs Base Lib.", "zh": "需要 Base Lib（基础库）。"}]

    def test_console_is_chinese_by_default(self):
        text = translate.render_console(self.blocks())
        self.assertIn("新增一匹马。", text)
        self.assertNotIn("Adds a horse.", text)

    def test_console_raw_shows_both(self):
        text = translate.render_console(self.blocks(), show_raw=True)
        self.assertIn("Adds a horse.", text)
        self.assertIn("新增一匹马。", text)

    def test_markdown_has_original_then_chinese_sections(self):
        md = translate.render_markdown("123", "Horse Mod", self.blocks(),
                                       verdict_lines=["可选 —— 判据：订阅 1"])
        self.assertLess(md.index("## 原文"), md.index("## 中文"))
        self.assertIn("Adds a horse.", md)
        self.assertIn("新增一匹马。", md)
        self.assertEqual(md.count("**[1]**"), 2)
        self.assertEqual(md.count("**[2]**"), 2)
        self.assertIn("## 结论", md)

    def test_empty_blocks_say_no_description(self):
        md = translate.render_markdown("1", "T", [])
        self.assertIn("没有描述，只有标题", md)
