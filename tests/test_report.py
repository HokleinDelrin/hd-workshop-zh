import unittest

from workshop import report, summarize

NOW = 1_760_000_000


def rec(pid, title, desc, subs, updated_off=30):
    return {"id": pid, "title": title, "desc": desc, "tags": ["Weapons"], "subs": subs,
            "updated": NOW - updated_off * 86400, "banned": False, "visibility": 0}


def rows():
    return [
        summarize.analyze(rec("111", "Big Weapons Pack",
                              "This mod adds a new weapons pack.", 900_000), now=NOW),
        summarize.analyze(rec("222", "Small Tweak",
                              "Adds a tiny tweak.", 25_000, 500), now=NOW),
        summarize.analyze(rec("333", "Dead Mod", "Old stuff.", 50_000, 3000), now=NOW),
    ]


META = {"generated_at": "2026-11-19 20:00", "source_note": "测试来源",
        "coverage_note": "测试范围", "gaps": ["没有 key"]}


class MarkdownTest(unittest.TestCase):
    def test_three_groups_and_show_command(self):
        md = report.build_markdown(108600, "Project Zomboid", rows(), META)
        for group in ("## 推荐装", "## 可选", "## 跳过"):
            self.assertIn(group, md)
        self.assertIn("python -m workshop show 111", md)
        self.assertIn("| 订阅数 | 最后更新 | 标题 | 一句话它改了什么 | 结论 |", md)

    def test_metadata_and_gaps_are_written(self):
        md = report.build_markdown(108600, "", rows(), META)
        self.assertIn("测试来源", md)
        self.assertIn("没有 key", md)
        self.assertIn("不登录 Steam", md)


class HtmlTest(unittest.TestCase):
    def test_self_contained(self):
        html = report.build_html(108600, "Project Zomboid", rows(), META)
        self.assertTrue(html.startswith("<!DOCTYPE html>"))
        self.assertIn("<style>", html)
        self.assertNotIn("http://", html.replace("http://www.w3.org", ""))
        self.assertIn("必装", html)

    def test_grouping_counts(self):
        buckets = report.grouped(rows())
        self.assertEqual(len(buckets["推荐装"]), 1)
        self.assertEqual(len(buckets["跳过"]), 1)
        self.assertEqual(len(buckets["可选"]), 1)
