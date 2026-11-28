import unittest

from tests import FIXTURES
from workshop import parse


class ExtractIdTest(unittest.TestCase):
    def test_accepts_bare_id(self):
        self.assertEqual(parse.extract_id("3467287775"), "3467287775")

    def test_accepts_full_url(self):
        url = "https://steamcommunity.com/sharedfiles/filedetails/?id=2400037703&searchtext="
        self.assertEqual(parse.extract_id(url), "2400037703")

    def test_accepts_changelog_and_workshop_url(self):
        self.assertEqual(
            parse.extract_id("https://steamcommunity.com/workshop/filedetails/?id=2945221351"),
            "2945221351")
        self.assertEqual(
            parse.extract_id("https://steamcommunity.com/sharedfiles/filedetails/changelog/2945221351"),
            "2945221351")

    def test_rejects_garbage(self):
        self.assertIsNone(parse.extract_id("没有编号的一句话"))
        self.assertIsNone(parse.extract_id(""))


class ItemPageTest(unittest.TestCase):
    """字段全部来自本地 fixture，不联网。"""

    @classmethod
    def setUpClass(cls):
        cls.info = parse.parse_item_page((FIXTURES / "item_page.html").read_text("utf-8"))

    def test_title_description_author(self):
        self.assertEqual(self.info["title"], "Example Overhaul Pack")
        self.assertIn("new weapons pack", self.info["description"])
        self.assertEqual(self.info["author"], "Some Author")

    def test_tags_are_url_decoded(self):
        self.assertIn("Build 42", self.info["tags"])
        self.assertIn("Weapons", self.info["tags"])

    def test_required_items_and_dlc(self):
        self.assertEqual(self.info["required_ids"], ["2392709985", "2400037703"])
        self.assertTrue(self.info["requires_dlc"])

    def test_incompatible_and_previews(self):
        self.assertTrue(any("Not compatible with Build 41" in h
                            for h in self.info["incompatible_hits"]))
        self.assertEqual(self.info["preview_count"], 2)
        self.assertIn("17 Oct, 2024", self.info["updated_label"])

    def test_missing_fields_do_not_raise(self):
        self.assertEqual(parse.parse_item_page("") , {})
        info = parse.parse_item_page("<html><body>empty</body></html>")
        self.assertEqual(info["tags"], [])
        self.assertEqual(info["required_ids"], [])
        self.assertFalse(info["requires_dlc"])
