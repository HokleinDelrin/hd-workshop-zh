"""`wish` 的离线单测：解析降级 / 前置缺失 / 版本三档 / 去重。全部不打真网。"""
import json
import time
import unittest

from workshop import version, wish, zh2en


def _rec(pid, subs=250_000, updated=0, banned=False, visibility=0, tags=None, title="", desc=""):
    return {"id": str(pid), "title": title or f"M{pid}", "desc": desc,
            "tags": list(tags or []), "subs": subs, "updated": updated,
            "appid": 108600, "banned": banned, "visibility": visibility}


def _game(**kw):
    base = {"ok": True, "label": "42.21", "major": 42, "branch": "42.21",
            "build_id": "26486631", "built_at": 1793974760, "updated_at": 1794233005,
            "branches": [], "routes": [], "notes": []}
    base.update(kw)
    return base


class Zh2EnLocalTest(unittest.TestCase):
    """本地同义词表：不联网也要能拆出 3–6 个英文检索词，并保留用户原话。"""

    def test_table_has_at_least_60_entries(self):
        self.assertGreaterEqual(zh2en.table_size(), 60)

    def test_storage_request(self):
        plan = zh2en.parse("我想要个能自动整理仓库/自动分类物品的模组")
        self.assertGreaterEqual(len(plan["queries"]), 3)
        self.assertLessEqual(len(plan["queries"]), 6)
        joined = " ".join(plan["queries"]).lower()
        for want in ("storage", "sorting", "automation"):
            self.assertIn(want, joined)
        self.assertEqual(plan["intent"], zh2en.INTENT_QOL)
        self.assertTrue(plan["pairs"])
        self.assertIn("仓库", plan["pairs"][0]["zh"])

    def test_longest_match_wins(self):
        plan = zh2en.parse("想要小地图")
        self.assertIn("minimap", plan["queries"])
        self.assertNotIn("map", plan["queries"])

    def test_i18n_intent(self):
        plan = zh2en.parse("想要中文补全")
        self.assertEqual(plan["intent"], zh2en.INTENT_I18N)
        self.assertIn("chinese", plan["queries"])

    def test_llm_failure_falls_back_to_local(self):
        """chat 抛异常 → 走本地表，并在 note 里写明原因。"""
        def boom(_payload, _key):
            raise RuntimeError("HTTP 401 鉴权失败")

        plan = wish.parse_request("想要更真实的天气", key="fake-key", chat=boom)
        self.assertEqual(plan["source"], "local")
        self.assertIn("zh2en", plan["note"])
        self.assertIn("鉴权失败", plan["note"])
        self.assertIn("weather", plan["queries"])

    def test_llm_success_path(self):
        def fake(_payload, _key):
            return json.dumps({"queries": ["weather overhaul", "climate", "seasons"],
                               "intent": "画面",
                               "pairs": [{"zh": "想要更真实的天气", "en": "weather overhaul"}]},
                              ensure_ascii=False)

        plan = wish.parse_request("想要更真实的天气", key="fake-key", chat=fake)
        self.assertEqual(plan["source"], "llm")
        self.assertEqual(plan["intent"], "画面")
        self.assertEqual(len(plan["queries"]), 3)
        self.assertEqual(plan["pairs"][0]["zh"], "想要更真实的天气")

    def test_llm_gives_too_few_queries_falls_back(self):
        def few(_payload, _key):
            return json.dumps({"queries": ["weather"], "intent": "画面", "pairs": []})

        plan = wish.parse_request("想要更真实的天气", key="fake-key", chat=few)
        self.assertEqual(plan["source"], "local")
        self.assertIn("weather", plan["queries"])
        self.assertIn("只给了 1 个检索词", plan["note"])


class VersionProbeTest(unittest.TestCase):
    """游戏当前版本的两条通路：成功解析 / 一路失败也要留住读数。"""

    def setUp(self):
        self._orig = version.net.get_json

    def tearDown(self):
        version.net.get_json = self._orig

    def test_steamcmd_branches(self):
        def fake(url, **_kw):
            if "steamcmd.net" in url:
                return {"data": {"108600": {"depots": {"branches": {
                    "public": {"buildid": "26486631", "timebuildupdated": "1793974760",
                               "timeupdated": "1794233005"},
                    "42.19": {"buildid": "24929653", "description": "Build 42.19.2",
                              "timebuildupdated": "1787665877"},
                    "42.21": {"buildid": "25485521", "description": "temporary fall-back",
                              "timebuildupdated": "1790178459"},
                    "legacy41": {"buildid": "24928713", "description": "Build 41.78.21",
                                 "timebuildupdated": "1787663102"},
                }}}}}
            return {"response": {"success": True, "up_to_date": False,
                                 "required_version": 1000}}

        version.net.get_json = fake
        game = version.probe("108600")
        self.assertTrue(game["ok"])
        self.assertEqual(game["label"], "42.21")      # 构建最晚的带号分支
        self.assertEqual(game["major"], 42)
        self.assertEqual(game["build_id"], "26486631")  # public 的 buildid
        self.assertEqual(game["updated_at"], 1794233005)
        self.assertEqual(len(game["routes"]), 2)
        self.assertTrue(all(r["ok"] for r in game["routes"]))

    def test_steamcmd_fails_but_readings_kept(self):
        def fake(url, **_kw):
            if "steamcmd.net" in url:
                from workshop import net
                raise net.NetError("steamcmd.net 请求失败（已试 2 次）：HTTP 403 Forbidden")
            return {"response": {"success": True, "up_to_date": False,
                                 "required_version": 1000,
                                 "message": "Client or server has uses outdated version"}}

        version.net.get_json = fake
        game = version.probe("108600")
        self.assertFalse(game["ok"])
        self.assertEqual(game["label"], "")
        self.assertIn("403", game["routes"][0]["detail"])
        self.assertIn("required_version=1000", game["routes"][1]["detail"])

    def test_tag_versions(self):
        self.assertEqual(version.tag_versions(["B41", "Vehicles", "Build 42"]), ["41", "42"])
        self.assertEqual(version.tag_versions(["42.1", "Sorting"]), ["42"])
        self.assertEqual(version.tag_versions(["Sorting", "Storage"]), [])


class FitTierTest(unittest.TestCase):
    """版本三档：标签优先、时间只兜底；四条优先级 + 缺前置单列。"""

    GAME_TS = 1794233005          # 2026-11-09
    DAY = 86400
    NOW = GAME_TS + 60 * DAY

    def fit(self, rec, game=None):
        return wish.fit(rec, None, game or _game(), now=self.NOW)

    # 1) 标签写了当前主版本 → 适配，时间只作附注（这就是 Better Sorting 那个错判）
    def test_tag_current_wins_over_time(self):
        rec = _rec(2313387159, subs=3314974, updated=self.GAME_TS - 59 * self.DAY,
                   tags=["Build 41", "Build 42"])
        info = self.fit(rec)
        self.assertEqual(info["tier"], wish.OK_TIER)
        self.assertIn("标签写了当前主版本", info["why"])
        self.assertIn("不参与判档", " ".join(info["readings"]))
        self.assertIn("早 59 天", " ".join(info["readings"]))
        self.assertIn("最近更新 119 天前", info["why"])

    # 2) 标签只有旧主版本 → 可能不适配，理由写标签，不看时间
    def test_tag_old_only_is_bad_by_tag_not_time(self):
        rec = _rec(2169435993, updated=self.NOW - self.DAY * 3, tags=["B41"])
        info = self.fit(rec)
        self.assertEqual(info["tier"], wish.BAD_TIER)
        self.assertEqual(info["tag_state"], "mismatch")
        self.assertIn("旧主版本", info["why"])
        self.assertNotIn("天（超过", info["why"])

    # 3) 标签与当前版本矛盾 → 待观察，两边读数都列出
    def test_tag_conflict_is_watch_with_both_readings(self):
        rec = _rec(9, updated=self.GAME_TS + self.DAY, tags=["Build 42", "Build 43"])
        info = self.fit(rec)
        self.assertEqual(info["tier"], wish.WATCH_TIER)
        self.assertEqual(info["tag_state"], "conflict")
        self.assertIn("42,43", " ".join(info["readings"]))
        self.assertIn("矛盾", info["why"])

    def test_tag_future_only_is_watch(self):
        rec = _rec(10, updated=self.GAME_TS, tags=["Build 43"])
        info = self.fit(rec)
        self.assertEqual(info["tier"], wish.WATCH_TIER)
        self.assertEqual(info["tag_state"], "conflict")

    # 4) 无版本标签才用时间，阈值 180 天
    def test_no_tag_within_180_days_is_ok(self):
        rec = _rec(11, updated=self.GAME_TS - 59 * self.DAY)
        info = self.fit(rec)
        self.assertEqual(info["tier"], wish.OK_TIER)
        self.assertEqual(info["tag_state"], "unlabeled")
        self.assertIn("未标注版本；最近更新", info["why"])

    def test_no_tag_beyond_180_days_is_bad(self):
        rec = _rec(12, updated=self.GAME_TS - 400 * self.DAY)
        info = self.fit(rec)
        self.assertEqual(info["tier"], wish.BAD_TIER)
        self.assertIn("超过 180 天", info["why"])

    def test_no_game_version_says_unlabeled(self):
        """游戏版本没取到：不许猜版本，读数里明写「未取得 / 未标注」，只用时间给档。"""
        rec = _rec(13, updated=self.GAME_TS)
        info = self.fit(rec, {"ok": False, "routes": []})
        self.assertEqual(info["tag_state"], "unlabeled")
        self.assertEqual(info["tier"], wish.OK_TIER)
        self.assertIn("未标注版本；最近更新", info["why"])
        self.assertIn("版本未取得", " ".join(info["readings"]))
        self.assertIn("版本未标注", " ".join(info["readings"]))

    def test_no_time_no_tag_is_watch(self):
        info = self.fit(_rec(14))
        self.assertEqual(info["tier"], wish.WATCH_TIER)
        self.assertIn("更新时间也没取到", info["why"])

    def test_readings_never_say_should_be_fine(self):
        for rec in (_rec(15, updated=self.GAME_TS), _rec(16),
                    _rec(17, updated=self.GAME_TS, tags=["B42"])):
            text = " ".join(self.fit(rec)["readings"])
            for banned in ("应该没问题", "应该没", "大概率"):
                self.assertNotIn(banned, text)


class RecallTest(unittest.TestCase):
    """候选召回：多检索词合并去重、按订阅量排序、无 key 走本地缓存。"""

    def test_dedupe_across_queries(self):
        a = _rec(1, subs=500)
        b = _rec(2, subs=900)
        calls = []

        def search(q):
            calls.append(q)
            return [a, b] if q == "sorting" else [b]

        out = wish.recall("108600", {"queries": ["sorting", "storage"]}, n=5,
                          key="k", search_fn=search, cache_fn=lambda: [])
        self.assertEqual(calls, ["sorting", "storage"])
        self.assertEqual(len(out["records"]), 2)
        self.assertEqual(list(out["records"]), ["2", "1"])       # 订阅量降序
        self.assertIn("QueryFiles", out["source"])

    def test_pool_capped_at_n_times_4(self):
        recs = [_rec(i, subs=i) for i in range(1, 41)]

        def search(_q):
            return recs

        out = wish.recall("108600", {"queries": ["sorting"]}, n=3, key="k",
                          search_fn=search, cache_fn=lambda: [])
        self.assertEqual(len(out["records"]), 12)

    def test_no_key_uses_cache_and_says_so(self):
        cached = [_rec(11, subs=50, title="Better Sorting", desc="sort your stash"),
                  _rec(12, subs=80, title="Something Else", desc="a weather mod")]
        out = wish.recall("108600", {"queries": ["sorting"]}, n=5, key="", cache_fn=lambda: cached)
        self.assertEqual(list(out["records"]), ["11"])
        self.assertIn("本地缓存", out["source"])
        self.assertTrue(any("不是实时全量" in gap for gap in out["gaps"]))


class GateTest(unittest.TestCase):
    """适配闸：封禁/可见性过滤、前置补齐或明写缺失。"""

    GAME = _game()

    def _gated(self, records, pages, details=None, n=5):
        details = details or {}

        def page_fn(pid):
            return pages.get(pid)

        def detail_fn(ids):
            got = {i: details[i] for i in ids if i in details}
            return got, [i for i in ids if i not in details]

        return wish.gate("108600", records, n=n, game=self.GAME,
                         now=time.time(), page_fn=page_fn, detail_fn=detail_fn)

    def test_banned_and_private_are_dropped(self):
        records = {"1": _rec(1, banned=True), "2": _rec(2, visibility=2), "3": _rec(3)}
        out = self._gated(records, {})
        self.assertEqual([r["id"] for r in out["rows"]], ["3"])
        self.assertTrue(any("封禁" in d for d in out["dropped"]))
        self.assertTrue(any("非公开" in d for d in out["dropped"]))

    def test_missing_prereq_is_added_as_row(self):
        records = {"10": _rec(10, subs=300)}
        pages = {"10": {"required_ids": ["77"], "tags": ["B42"]}}
        out = self._gated(records, pages, details={"77": _rec(77, subs=10, title="Lib")})
        ids = [r["id"] for r in out["rows"]]
        self.assertIn("77", ids)
        row = next(r for r in out["rows"] if r["id"] == "77")
        self.assertEqual(row["prereq_of"], "10")
        self.assertIn("前置", row["title"])

    def test_unfetchable_prereq_is_named(self):
        records = {"10": _rec(10)}
        pages = {"10": {"required_ids": ["88"], "tags": ["B42"]}}
        out = self._gated(records, pages, details={})
        row = next(r for r in out["rows"] if r["id"] == "10")
        self.assertEqual(row["missing_pre"], ["88"])

    def test_prereq_already_in_pool_is_not_duplicated(self):
        records = {"10": _rec(10, subs=300_000), "77": _rec(77, subs=200_000)}
        pages = {"10": {"required_ids": ["77"]}, "77": {}}
        out = self._gated(records, pages)
        self.assertEqual([r["id"] for r in out["rows"]].count("77"), 1)

    def test_unreadable_page_says_not_read_not_no_prereq(self):
        """物品页取不到（429）时不许把前置写成「无」。"""
        out = self._gated({"10": _rec(10)}, pages={})       # page_fn 返回 None
        row = out["rows"][0]
        self.assertFalse(row["page_ok"])
        self.assertTrue(any("未读到" in r for r in row["readings"]))
        self.assertIn("未读到", wish._prereq_cell(row))
        plan = zh2en.parse("想要整理仓库")
        md = wish.render_markdown("108600", "想要整理仓库", plan,
                                  {"source": "本地缓存", "note": "", "gaps": []}, out)
        self.assertIn("未读到（物品页取不到）", md)

    def test_rows_sorted_by_tier_then_subs(self):
        game_ts = self.GAME["updated_at"]
        records = {
            "1": _rec(1, subs=10_000, updated=game_ts - 500 * 86400),        # 无标签 → 可能不适配
            "2": _rec(2, subs=20_000, updated=game_ts + 86400),              # 无标签 → 适配
            "3": _rec(3, subs=30_000, updated=game_ts, tags=["Build 43"]),   # 冲突 → 待观察
        }
        out = self._gated(records, {})
        self.assertEqual([r["tier"] for r in out["rows"]],
                         [wish.OK_TIER, wish.WATCH_TIER, wish.BAD_TIER])

    def test_missing_prereq_has_own_reading_line(self):
        out = self._gated({"10": _rec(10)}, {"10": {"required_ids": ["88"]}}, details={})
        row = out["rows"][0]
        self.assertTrue(any(r.startswith("缺前置：88") for r in row["readings"]))
        self.assertEqual(row["tier"], wish.WATCH_TIER)     # 缺前置不改档位


class LowEvidenceTest(unittest.TestCase):
    """订阅量下限：无版本标签且 subs < 5000 → 「少人验证」，不进主推荐；有标签不受影响。"""

    GAME_TS = 1794233005
    DAY = 86400

    def fit(self, rec):
        return wish.fit(rec, None, _game(), now=self.GAME_TS)

    def test_low_subs_without_tag_is_low_evidence(self):
        info = self.fit(_rec(21, subs=1200, updated=self.GAME_TS - self.DAY))
        self.assertEqual(info["tier"], wish.LOW_EVIDENCE)
        self.assertIn("少人验证（订阅 1,200）", info["tier_text"])
        self.assertIn("不进主推荐", " ".join(info["readings"]))

    def test_low_subs_with_tag_keeps_tag_verdict(self):
        info = self.fit(_rec(22, subs=120, updated=self.GAME_TS - self.DAY, tags=["B42"]))
        self.assertEqual(info["tier"], wish.OK_TIER)

    def test_gate_moves_low_evidence_to_reference(self):
        records = {"31": _rec(31, subs=300_000, updated=self.GAME_TS, tags=["B42"]),
                   "32": _rec(32, subs=800, updated=self.GAME_TS)}
        out = wish.gate("108600", records, n=5, game=_game(), now=self.GAME_TS,
                        page_fn=lambda _p: {"required_ids": [], "tags": []},
                        detail_fn=lambda ids: ({}, list(ids)))
        self.assertEqual([r["id"] for r in out["rows"]], ["31"])
        self.assertEqual([r["id"] for r in out["reference"]], ["32"])

    def test_report_lists_reference_section(self):
        records = {"31": _rec(31, subs=300_000, updated=self.GAME_TS, tags=["B42"]),
                   "32": _rec(32, subs=800, updated=self.GAME_TS, title="Obscure Mod")}
        out = wish.gate("108600", records, n=5, game=_game(), now=self.GAME_TS,
                        page_fn=lambda _p: {"required_ids": [], "tags": []},
                        detail_fn=lambda ids: ({}, list(ids)))
        plan = zh2en.parse("想要整理仓库")
        md = wish.render_markdown("108600", "想要整理仓库", plan,
                                  {"source": "本地缓存", "note": "", "gaps": []}, out)
        self.assertIn("## 参考（少人验证，不进主推荐）", md)
        self.assertIn("Obscure Mod", md)
        console = wish.render_console("想要整理仓库", plan,
                                      {"source": "本地缓存", "note": "", "gaps": []}, out)
        self.assertIn("参考（少人验证", console)


class ReportTest(unittest.TestCase):
    """报告目录/文件名的形状，以及正文必须带读数、不许出现没读数的话。"""

    def test_markdown_shape(self):
        plan = zh2en.parse("想要能自动分类整理仓库物品的")
        recalled = {"source": "本地缓存/合集（降级，非实时全量）",
                    "note": "本次候选来自本地缓存/合集，不是实时全量", "gaps": []}
        rec = _rec(2313387159, subs=1_400_000, updated=1794233005 - 86400, tags=["B42"],
                   title="Better Sorting")
        gated = wish.gate("108600", {"2313387159": rec}, n=5, game=_game(),
                          page_fn=lambda _p: {"required_ids": [], "tags": ["B42"]},
                          detail_fn=lambda ids: ({}, list(ids)))
        md = wish.render_markdown("108600", "想要能自动分类整理仓库物品的", plan,
                                  recalled, gated)
        self.assertIn("# 许愿：", md)
        self.assertIn("最省事的装法", md)
        self.assertIn("游戏侧：", md)
        self.assertIn("标签版本：", md)
        self.assertIn("不是实时全量", md)
        for banned in ("应该没问题", "应该没"):
            self.assertNotIn(banned, md)
        console = wish.render_console("想要能自动分类整理仓库物品的", plan, recalled, gated)
        self.assertIn("Better Sorting", console)


if __name__ == "__main__":
    unittest.main()
