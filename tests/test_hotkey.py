"""hotkey 模式的离线测试：全是纯函数 + 一次性注册表键，不联网、不真按键。

覆盖（对应用户验收里的 6 条）：
  1) 热键解析/格式化        2) HotKey ID 冲突时顺延
  3) 配置读取（缺/坏/半份）  4) 托盘菜单映射
  5) 复制格式               6) 无网络时不崩
外加：Run 项命令必须 pythonw、注册表往返（用临时键，测完删干净）
"""
import argparse
import json
import queue
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from workshop import accel, autostart, cli, config, hotkey, hotkey_view, tray, wish


class AccelTest(unittest.TestCase):
    def test_default_hotkey_parses(self):
        mods, vk = accel.parse_accel("Ctrl+Alt+W")
        self.assertEqual(mods, accel.MOD_CONTROL | accel.MOD_ALT)
        self.assertEqual(vk, ord("W"))

    def test_tolerates_case_space_and_chinese(self):
        self.assertEqual(accel.parse_accel("ctrl + alt + w"), accel.parse_accel("Ctrl+Alt+W"))
        self.assertEqual(accel.parse_accel("控制+Alt+W"), accel.parse_accel("Ctrl+Alt+W"))

    def test_function_keys_and_modifier_only_rejected(self):
        mods, vk = accel.parse_accel("Ctrl+Shift+F12")
        self.assertEqual(vk, 0x7B)
        self.assertEqual(mods, accel.MOD_CONTROL | accel.MOD_SHIFT)
        with self.assertRaises(accel.AccelError):
            accel.parse_accel("Ctrl+Alt")
        with self.assertRaises(accel.AccelError):
            accel.parse_accel("")
        with self.assertRaises(accel.AccelError):
            accel.parse_accel("Ctrl+Nope")

    def test_format_roundtrip(self):
        for text in ("Ctrl+Alt+W", "Ctrl+Shift+F5", "Win+Alt+Space"):
            mods, vk = accel.parse_accel(text)
            self.assertEqual(accel.parse_accel(accel.format_accel(mods, vk)), (mods, vk))


class HotkeyIdTest(unittest.TestCase):
    """ID 冲突：先用的 id 被占就顺延，组合全被占就返回 None。"""

    def test_ids_are_sequential_and_unique(self):
        ids = accel.candidate_ids()
        self.assertEqual(ids[0], accel.HOTKEY_BASE_ID)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(ids, list(range(ids[0], ids[0] + len(ids))))

    def test_taken_id_falls_through_to_next(self):
        taken = {accel.HOTKEY_BASE_ID}

        def register(_mods, _vk, hotkey_id):
            return hotkey_id not in taken

        picked = accel.pick_registration(["Ctrl+Alt+W"], register)
        self.assertIsNotNone(picked)
        text, hotkey_id, mods, vk = picked
        self.assertEqual(text, "Ctrl+Alt+W")
        self.assertEqual(hotkey_id, accel.HOTKEY_BASE_ID + 1)
        self.assertEqual((mods, vk), accel.parse_accel("Ctrl+Alt+W"))

    def test_taken_accel_falls_back_to_next_accel(self):
        def register(mods, vk, hotkey_id):
            return (mods, vk) == accel.parse_accel("Ctrl+Shift+W")

        picked = accel.pick_registration(["Ctrl+Alt+W", "Ctrl+Shift+W"], register)
        self.assertEqual(picked[0], "Ctrl+Shift+W")

    def test_all_taken_returns_none(self):
        self.assertIsNone(accel.pick_registration(["Ctrl+Alt+W"], lambda *a: False))

    def test_accel_list_skips_broken_entries(self):
        self.assertEqual(accel.accel_list({"hotkey": "Ctrl+Alt+", "fallback_hotkeys": ["Ctrl+Shift+W"]}),
                         ["Ctrl+Shift+W"])
        self.assertEqual(accel.accel_list({}), ["Ctrl+Alt+W"])


class ConfigTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "WorkshopZh" / "config.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_missing_file_returns_defaults(self):
        cfg = config.load_config(self.path)
        self.assertEqual(cfg["hotkey"], "Ctrl+Alt+W")
        self.assertEqual((cfg["width"], cfg["height"]), (520, 360))
        self.assertFalse(cfg["autostart"])

    def test_broken_json_returns_defaults(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("{ 这不是 json", "utf-8")
        self.assertEqual(config.load_config(self.path)["hotkey"], "Ctrl+Alt+W")

    def test_partial_config_merges(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({"hotkey": "Ctrl+Shift+H", "width": "9999"}),
                             "utf-8")
        cfg = config.load_config(self.path)
        self.assertEqual(cfg["hotkey"], "Ctrl+Shift+H")
        self.assertEqual(cfg["width"], 1200)          # 超范围被夹回去
        self.assertEqual(cfg["height"], 360)          # 缺字段补默认
        self.assertEqual(cfg["fallback_hotkeys"], config.DEFAULTS["fallback_hotkeys"])

    def test_save_then_load_roundtrip_and_garbage_types(self):
        config.save_config({"hotkey": " Ctrl+Alt+Q ", "width": 600, "autostart": False},
                           self.path)
        cfg = config.load_config(self.path)
        self.assertEqual(cfg["hotkey"], "Ctrl+Alt+Q")
        self.assertEqual(cfg["width"], 600)
        self.assertFalse(cfg["autostart"])
        self.assertEqual(config._clean({"width": "abc"})["width"], 520)


class TrayMenuTest(unittest.TestCase):
    def test_menu_model_maps_ids_to_actions(self):
        model = tray.menu_model()
        self.assertEqual([item["action"] for item in model], ["show", "quit"])
        self.assertEqual([item["label"] for item in model], ["显示小窗", "退出"])
        self.assertEqual(len({item["id"] for item in model}), len(model))

    def test_action_for_unknown_id(self):
        self.assertEqual(tray.action_for(1), "show")
        self.assertEqual(tray.action_for(2), "quit")
        self.assertIsNone(tray.action_for(0))
        self.assertIsNone(tray.action_for(999))
        self.assertIsNone(tray.action_for(None))

    def test_tray_callback_message_does_not_collide_with_menu_ids(self):
        self.assertGreater(tray.TRAY_CALLBACK, 0x8000)


class CopyFormatTest(unittest.TestCase):
    def test_copy_command(self):
        self.assertEqual(hotkey_view.copy_command("2945221351"),
                         "python -m workshop show 2945221351")
        self.assertEqual(hotkey_view.copy_command(2945221351),
                         "python -m workshop show 2945221351")

    def test_render_result_has_verdict_three_lines_and_command(self):
        rec = {"id": "123456789", "title": "Example Overhaul", "desc": "adds a gun",
               "tags": ["Weapons"], "subs": 120000, "updated": 1700000000}
        info = {"title": "Example Overhaul", "verdict": "必装", "subs": 120000,
                "updated": 1700000000, "lines": ["①这是什么：武器/装备", "②改了：新增",
                                                 "③值不值得装：**必装**"],
                "incompatible": [], "required_ids": []}
        parts = hotkey_view.render_result(rec, info)
        text = "".join(t for t, _ in parts)
        self.assertIn("必装", text)
        self.assertIn("①这是什么", text)
        self.assertIn("③值不值得装", text)
        self.assertIn("python -m workshop show 123456789", text)
        self.assertIn(("必装\n", "必装"), parts)          # 结论单独上色 tag

    def test_hotkey_hint_mentions_esc_and_tray(self):
        hint = hotkey_view.hotkey_hint("Ctrl+Alt+W")
        self.assertIn("Ctrl+Alt+W", hint)
        self.assertIn("Esc", hint)
        self.assertIn("托盘", hint)


class OfflineNoCrashTest(unittest.TestCase):
    """没网时必须给出人话，而不是抛异常把窗口弄死。"""

    def test_network_error_becomes_text(self):
        def boom(_ids):
            raise OSError("网络不可达")

        def boom_page(_pid):
            raise OSError("网络不可达")

        result = hotkey_view.safe_lookup("https://steamcommunity.com/sharedfiles/filedetails/?id=12345",
                                         fetch_details=boom, fetch_page=boom_page)
        self.assertFalse(result["ok"])
        self.assertEqual(result["pid"], "12345")
        text = "".join(t for t, _ in result["parts"])
        self.assertIn("出错了", text)
        self.assertIn("网络不可达", text)

    def test_bad_input_and_missing_item(self):
        result = hotkey_view.safe_lookup("这不是链接")
        self.assertFalse(result["ok"])
        self.assertIn("没能", "".join(t for t, _ in result["parts"]))

        empty = hotkey_view.safe_lookup("12345678",
                                        fetch_details=lambda _ids: ({}, []),
                                        fetch_page=lambda _pid: None,
                                        analyze=lambda rec, page: {})
        self.assertFalse(empty["ok"])
        self.assertIn("什么都没取到", "".join(t for t, _ in empty["parts"]))

    def test_success_path_uses_injected_fetchers(self):
        pid = "12345678"
        rec = {"id": pid, "title": "T", "desc": "d", "tags": [], "subs": 10, "updated": 0}
        info = {"title": "T", "verdict": "看口味", "subs": 10, "updated": 0,
                "lines": ["l1", "l2", "l3"]}
        result = hotkey_view.safe_lookup(pid,
                                         fetch_details=lambda _ids: ({pid: rec}, []),
                                         fetch_page=lambda _pid: {},
                                         analyze=lambda r, p: info)
        self.assertTrue(result["ok"])
        self.assertEqual(result["copy"], f"python -m workshop show {pid}")
        self.assertIn("看口味", result["status"])


class HotkeyWishRowTest(unittest.TestCase):
    """热键小窗里必须有「许愿」那一行（不注册热键、不联网、不弹真窗口）。"""

    def _app(self):
        import tkinter as tk
        try:
            probe = tk.Tk()
            probe.destroy()
        except tk.TclError as exc:                  # 无图形环境时跳过
            self.skipTest(f"没有 Tk 可用：{exc}")
        cfg = {"hotkey": "Ctrl+Alt+W", "clipboard": False, "topmost": False,
               "width": 520, "height": 360, "appid": "108600"}
        return hotkey.HotkeyApp(cfg, queue.Queue())

    def test_wish_row_exists_and_is_callable(self):
        app = self._app()
        try:
            app.root.update()
            self.assertTrue(hasattr(app, "wish_entry"))
            self.assertEqual(app.wish_entry.get(), "")
            self.assertTrue(callable(app.wish_lookup))
            # 空输入只改状态栏，不发请求
            app.wish_lookup()
            self.assertIn("许愿", app.status.cget("text"))
            self.assertFalse(app.busy)
        finally:
            app.quit()

    def test_wish_render_failure_does_not_crash(self):
        app = self._app()
        try:
            app.root.update()
            app.render_wish({"ok": True, "result": {"ok": False, "reason": "候选池是空的"}})
            self.assertIn("候选池是空的", app.out.get("1.0", "end"))
            app.render_wish({"ok": False, "parts": [("许愿失败：boom\n", "")]})
            self.assertIn("boom", app.out.get("1.0", "end"))
        finally:
            app.quit()

    def test_wish_render_uses_shared_parts(self):
        app = self._app()
        try:
            app.root.update()
            tags = [t for t in app.out.tag_names() if t.startswith("t:")]
            self.assertEqual(sorted(tags), sorted("t:" + k for k in wish.TIER_COLORS))
        finally:
            app.quit()


class AutostartTest(unittest.TestCase):
    """用临时 Run 子键往返，绝不碰真的 WorkshopHotkey 值。"""

    TMP_KEY = r"Software\WorkshopZhTest\Run"

    def tearDown(self):
        autostart.remove_autostart(self.TMP_KEY)

    def test_command_uses_pythonw_and_absolute_paths(self):
        cmd = autostart.build_command(pythonw=r"C:\Py\pythonw.exe",
                                      launcher=r"C:\Proj Dir\hotkey-launcher.pyw")
        self.assertIn("pythonw.exe", cmd)
        self.assertIn('"C:\\Proj Dir\\hotkey-launcher.pyw"', cmd)
        self.assertNotIn("python.exe\"", cmd)

    def test_pythonw_path_never_points_at_python_exe(self):
        self.assertTrue(autostart.pythonw_path().lower().endswith("pythonw.exe"))

    def test_registry_roundtrip(self):
        # 本机 HKCU 若禁止写（沙箱/受限账户），这条测不了，跳过硬说绿。
        try:
            import winreg
            key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, self.TMP_KEY)
            winreg.CloseKey(key)
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, self.TMP_KEY)
        except OSError as exc:                      # PermissionError 也是 OSError
            self.skipTest(f"本机不能写 HKCU（{exc.__class__.__name__}），跳过注册表往返")
        cmd = autostart.write_autostart('"C:\\x\\pythonw.exe" "C:\\x\\l.pyw"',
                                        key=self.TMP_KEY)
        self.assertTrue(cmd)
        self.assertEqual(autostart.read_autostart(self.TMP_KEY), cmd)
        self.assertTrue(autostart.remove_autostart(self.TMP_KEY))
        self.assertIsNone(autostart.read_autostart(self.TMP_KEY))

    def test_quote_only_when_needed(self):
        self.assertEqual(autostart.quote("C:\\a\\b.exe"), "C:\\a\\b.exe")
        self.assertEqual(autostart.quote("C:\\a b\\c.exe"), '"C:\\a b\\c.exe"')
        self.assertEqual(autostart.quote("C:\\项目\\c.exe"), "C:\\项目\\c.exe")

    def test_build_command_empty_for_frozen_exe(self):
        """打包版没有 hotkey-launcher.pyw：不生成（也就不会写入）坏的自启命令。"""
        with mock.patch.object(sys, "frozen", True, create=True), \
                mock.patch.object(sys, "executable", r"C:\App\WorkshopZh.exe"):
            self.assertEqual(autostart.build_command(), "")

    def test_build_command_empty_when_source_launcher_missing(self):
        with tempfile.TemporaryDirectory() as td:
            missing = Path(td) / "hotkey-launcher.pyw"
            with mock.patch.object(autostart, "LAUNCHER", missing):
                self.assertEqual(autostart.build_command(), "")

    def test_write_autostart_refuses_empty_command(self):
        with mock.patch.object(autostart, "build_command", return_value=""), \
                mock.patch.object(autostart, "remove_autostart") as remove:
            self.assertEqual(autostart.write_autostart(), "")
            self.assertEqual(autostart.write_autostart(command=""), "")
        remove.assert_not_called()

    def test_sync_enabled_without_valid_command_does_not_touch_registry(self):
        with mock.patch.object(autostart, "build_command", return_value=""), \
                mock.patch.object(autostart, "write_autostart") as write, \
                mock.patch.object(autostart, "remove_autostart") as remove:
            self.assertEqual(autostart.sync_autostart(True, key=self.TMP_KEY), "")
        write.assert_not_called()
        remove.assert_not_called()

    def test_is_installed_false_without_valid_expected_command(self):
        with mock.patch.object(autostart, "read_autostart", return_value="whatever"), \
                mock.patch.object(autostart, "build_command", return_value=""):
            self.assertFalse(autostart.is_installed())


class HotkeyAutostartCliTest(unittest.TestCase):
    """普通 hotkey 启动默认不写自启；--no-autostart 强制不写；配置显式 true 才交给 run 判断。"""

    def _run(self, no_autostart=False):
        args = argparse.Namespace(check=False, show=False, no_autostart=no_autostart,
                                  no_clipboard=False)
        with mock.patch.object(config, "load_config", return_value=dict(config.DEFAULTS)), \
                mock.patch.object(hotkey, "run", return_value=0) as run:
            self.assertEqual(cli.cmd_hotkey(args), 0)
        return run.call_args.kwargs

    def test_default_does_not_force_autostart_on(self):
        self.assertIsNone(self._run(no_autostart=False)["autostart_enabled"])

    def test_no_autostart_flag_forces_off(self):
        self.assertIs(self._run(no_autostart=True)["autostart_enabled"], False)


if __name__ == "__main__":
    unittest.main()
