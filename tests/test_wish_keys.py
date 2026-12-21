"""wish.run() 的 key 路由回归：Steam key 只给召回，DeepSeek 解析只用 DEEPSEEK_API_KEY。

全部离线：mock translate._chat 与 wish.recall，不发任何网络请求、不写报告。
"""
import json
import os
import unittest
from unittest import mock

from workshop import translate, wish


class WishRunKeyRoutingTest(unittest.TestCase):
    TEXT = "想要能自动分类整理仓库物品的"

    def _run(self, env, chat_side_effect):
        empty_recall = {"records": [], "source": "test-mock", "note": "", "gaps": []}
        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(translate, "_chat", side_effect=chat_side_effect) as chat_mock, \
                mock.patch.object(wish, "recall", return_value=empty_recall) as recall_mock:
            result = wish.run("108600", self.TEXT, n=3, save=False)
        return result, chat_mock, recall_mock

    @staticmethod
    def _fake_chat(calls):
        def fake(payload, key):
            calls.append(key)
            return json.dumps({"queries": ["storage", "sorting", "automation"],
                               "intent": "QoL",
                               "pairs": [{"zh": "自动分类整理仓库物品", "en": "storage sorting"}]},
                              ensure_ascii=False)
        return fake

    def test_both_keys_parse_with_deepseek_key_and_recall_with_steam_key(self):
        seen = []
        result, chat_mock, recall_mock = self._run(
            {"STEAM_API_KEY": "steam-test", "DEEPSEEK_API_KEY": "ds-test"},
            self._fake_chat(seen))
        self.assertEqual(seen, ["ds-test"])
        self.assertEqual([c.args[1] for c in chat_mock.call_args_list], ["ds-test"])
        self.assertEqual(recall_mock.call_args.kwargs["key"], "steam-test")
        self.assertEqual(result["plan"]["source"], "llm")
        self.assertEqual(result["plan"]["queries"], ["storage", "sorting", "automation"])

    def test_steam_key_only_falls_back_to_local_without_calling_deepseek(self):
        forbidden = AssertionError("只有 STEAM_API_KEY 时不应调用 DeepSeek")
        result, chat_mock, recall_mock = self._run(
            {"STEAM_API_KEY": "steam-test"}, forbidden)
        chat_mock.assert_not_called()
        self.assertEqual(result["plan"]["source"], "local")
        self.assertIn("DEEPSEEK_API_KEY", result["plan"]["note"])
        self.assertIn("未设置", result["plan"]["note"])
        self.assertEqual(recall_mock.call_args.kwargs["key"], "steam-test")
        self.assertFalse(result["ok"])
        self.assertIn("候选池是空的", result["reason"])

    def test_deepseek_key_only_parses_with_llm(self):
        seen = []
        result, chat_mock, recall_mock = self._run(
            {"DEEPSEEK_API_KEY": "ds-test"}, self._fake_chat(seen))
        self.assertEqual(seen, ["ds-test"])
        self.assertEqual([c.args[1] for c in chat_mock.call_args_list], ["ds-test"])
        self.assertEqual(recall_mock.call_args.kwargs["key"], "")
        self.assertEqual(result["plan"]["source"], "llm")
        self.assertEqual(len(result["plan"]["queries"]), 3)
