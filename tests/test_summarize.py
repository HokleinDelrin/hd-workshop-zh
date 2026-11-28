import unittest

from workshop import summarize

NOW = 1_760_000_000


def rec(**kw):
    base = {"id": "1", "title": "Example Mod", "desc": "", "tags": [], "subs": 0,
            "updated": NOW - 30 * 86400, "banned": False, "visibility": 0}
    base.update(kw)
    return base


class VerdictTest(unittest.TestCase):
    def test_sure_tier_needs_subs_fresh_no_prereq(self):
        out = summarize.analyze(rec(subs=1_300_000, desc="This mod adds horses."), now=NOW)
        self.assertEqual(out["verdict"], "必装")
        self.assertIn("订阅 1,300,000", out["reasons"][0])

    def test_prereq_downgrades_to_optional(self):
        page = {"required_ids": ["2392709985"]}
        out = summarize.analyze(rec(subs=1_300_000, desc="Adds weapons."), page, now=NOW)
        self.assertEqual(out["verdict"], "可选")
        self.assertTrue(any("前置" in w for w in out["reasons"]))

    def test_banned_is_do_not_install(self):
        out = summarize.analyze(rec(subs=900_000, banned=True), now=NOW)
        self.assertEqual(out["verdict"], "别装")
        self.assertEqual(summarize.group_of(out["verdict"]), "跳过")

    def test_stale_mod_is_do_not_install(self):
        out = summarize.analyze(rec(subs=50_000, updated=NOW - 2700 * 86400), now=NOW)
        self.assertEqual(out["verdict"], "别装")

    def test_four_years_stale_is_taste_not_no(self):
        out = summarize.analyze(rec(subs=50_000, updated=NOW - 1800 * 86400), now=NOW)
        self.assertEqual(out["verdict"], "看口味")

    def test_low_subs_is_taste(self):
        out = summarize.analyze(rec(subs=300, updated=NOW - 400 * 86400), now=NOW)
        self.assertEqual(out["verdict"], "看口味")
        self.assertEqual(summarize.group_of(out["verdict"]), "可选")

    def test_dlc_requirement_downgrades(self):
        out = summarize.analyze(rec(subs=1_300_000, desc="Adds maps."),
                                {"requires_dlc": True}, now=NOW)
        self.assertEqual(out["verdict"], "可选")
        self.assertTrue(any("DLC" in w for w in out["reasons"]))

    def test_incompatible_flag_is_reported(self):
        page = {"incompatible_hits": ["Not compatible with Build 41 saves"]}
        out = summarize.analyze(rec(subs=1_300_000), page, now=NOW)
        self.assertIn("不兼容", out["lines"][2])


class SummaryTextTest(unittest.TestCase):
    def test_empty_description_is_stated_not_guessed(self):
        out = summarize.analyze(rec(title="Something Mod", desc="", subs=10), now=NOW)
        self.assertIn("没有描述，只有标题", out["lines"][0])
        self.assertIn("[原文]", out["lines"][0])

    def test_english_is_kept_with_original_marker(self):
        out = summarize.analyze(
            rec(desc="This mod adds a new weapons pack and replaces vanilla textures.",
                tags=["Weapons"]), now=NOW)
        self.assertIn("[原文]", out["lines"][0])
        self.assertIn("this mod adds", out["lines"][0].lower())
        self.assertIn("武器", out["lines"][1])

    def test_three_lines_and_show_command(self):
        out = summarize.analyze(rec(subs=1234), now=NOW)
        self.assertEqual(len(out["lines"]), 3)
        self.assertEqual(out["lines"][0][0], "①")
        self.assertEqual(out["lines"][1][0], "②")
        self.assertEqual(out["lines"][2][0], "③")
        self.assertEqual(out["show_cmd"], "python -m workshop show 1")

    def test_unmapped_tag_kept_raw(self):
        out = summarize.analyze(rec(tags=["SomethingWeird"]), now=NOW)
        self.assertIn("`SomethingWeird`", out["lines"][1])

    def test_image_only_description_is_skipped(self):
        out = summarize.analyze(
            rec(desc="https://i.imgur.com/2FI3jwK.png\nThis mod sorts every container."), now=NOW)
        self.assertIn("This mod sorts every container", out["lines"][0])
        self.assertNotIn("imgur", out["lines"][0])

    def test_only_links_says_so(self):
        out = summarize.analyze(rec(desc="https://i.imgur.com/a.png"), now=NOW)
        self.assertIn("只有图片/链接", out["lines"][0])
