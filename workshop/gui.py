"""常驻小窗：粘 Steam 链接或 ID 查单个模组，给出规则摘要 + 结论（不调用翻译）。

第二行「看缓存里的热门」只读本地缓存并按关键词过滤，不联网也不使用 key；
只用 tkinter（标准库）。窗口可置顶，方便和 Steam 并排摆着用。
"""
from __future__ import annotations

import os
import threading
import tkinter as tk
from tkinter import ttk

from . import cache, steam, summarize, wish
from .parse import extract_id

BG = "#fbfbfb"
FG = "#1c1c1c"
MUTED = "#666"
COLORS = {"必装": "#0f7b3f", "可选": "#8a6100", "看口味": "#5a5a8a", "别装": "#8c2f2f"}
# wish 的档位配色由 wish 自己定义，两个界面共用一份（别在这里另写）
TIER_COLORS = wish.TIER_COLORS


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.busy = False
        root.title("工坊助手 · Workshop 中文速览")
        root.geometry("760x600")
        root.minsize(620, 460)
        root.configure(bg=BG)

        top = tk.Frame(root, bg=BG)
        top.pack(fill="x", padx=12, pady=(12, 6))

        tk.Label(top, text="粘贴工坊链接或 ID：", bg=BG, fg=FG).pack(side="left")
        self.entry = tk.Entry(top, font=("Consolas", 11))
        self.entry.pack(side="left", fill="x", expand=True, padx=(6, 6))
        self.entry.bind("<Return>", lambda _e: self.lookup())
        ttk.Button(top, text="查（Enter）", command=self.lookup).pack(side="left")

        row2 = tk.Frame(root, bg=BG)
        row2.pack(fill="x", padx=12, pady=(0, 6))
        tk.Label(row2, text="游戏 appid：", bg=BG, fg=FG).pack(side="left")
        self.appid = tk.Entry(row2, width=10, font=("Consolas", 11))
        self.appid.insert(0, "108600")
        self.appid.pack(side="left")
        tk.Label(row2, text="关键词：", bg=BG, fg=FG).pack(side="left", padx=(10, 0))
        self.keyword = tk.Entry(row2, width=16, font=("Consolas", 11))
        self.keyword.pack(side="left", padx=(4, 8))
        ttk.Button(row2, text="看缓存里的热门", command=self.show_cached).pack(side="left")
        self.topmost = tk.BooleanVar(value=False)
        ttk.Checkbutton(row2, text="窗口置顶", variable=self.topmost,
                        command=self.toggle_top).pack(side="left", padx=8)

        row3 = tk.Frame(root, bg=BG)
        row3.pack(fill="x", padx=12, pady=(0, 6))
        tk.Label(row3, text="许愿（一句中文需求）：", bg=BG, fg=FG).pack(side="left")
        self.wish_entry = tk.Entry(row3, font=("Microsoft YaHei UI", 10))
        self.wish_entry.pack(side="left", fill="x", expand=True, padx=(6, 6))
        self.wish_entry.bind("<Return>", lambda _e: self.wish_lookup())
        ttk.Button(row3, text="许愿（Enter）", command=self.wish_lookup).pack(side="left")

        self.status = tk.Label(root, text="就绪。粘链接或 ID 查单个（规则摘要 + 结论，不翻译）；第二行只读本地缓存；许愿需 Steam key 或已有本地缓存。",
                               bg=BG, fg=MUTED, anchor="w")
        self.status.pack(fill="x", padx=12)
        self.out = tk.Text(root, wrap="word", font=("Microsoft YaHei UI", 10),
                           bg="white", fg=FG, relief="flat", padx=10, pady=8)
        self.out.pack(fill="both", expand=True, padx=12, pady=8)
        for verdict, color in COLORS.items():
            self.out.tag_configure(verdict, foreground=color, font=("Microsoft YaHei UI", 10, "bold"))
        for tier, color in TIER_COLORS.items():
            self.out.tag_configure("t:" + tier, foreground=color,
                                   font=("Microsoft YaHei UI", 10, "bold"))
        self.out.tag_configure("h1", font=("Microsoft YaHei UI", 12, "bold"))
        self.out.tag_configure("muted", foreground=MUTED)
        self.out.tag_configure("cmd", font=("Consolas", 9), foreground="#333")

    # ---------------------------------------------------------------- UI
    def toggle_top(self):
        self.root.attributes("-topmost", bool(self.topmost.get()))

    def write(self, text, tag=None):
        self.out.insert("end", text, tag or ())
        self.out.see("end")

    def clear(self):
        self.out.delete("1.0", "end")

    def set_status(self, text):
        self.status.configure(text=text)

    # ---------------------------------------------------------------- 动作
    def lookup(self):
        if self.busy:
            return
        target = self.entry.get().strip()
        pid = extract_id(target)
        if not pid:
            self.clear()
            self.write("没能从这串内容里认出工坊 ID。\n"
                       "支持的写法：1234567890 / https://steamcommunity.com/sharedfiles/filedetails/?id=1234567890\n",
                       "muted")
            return
        self.busy = True
        self.set_status(f"正在查 {pid} …")
        threading.Thread(target=self._lookup_worker, args=(pid,), daemon=True).start()

    def _lookup_worker(self, pid):
        try:
            details, _missing = steam.fetch_details([pid])
            page = steam.fetch_item_page(pid)
            rec = details.get(pid)
            if not rec and page:
                rec = {"id": pid, "title": page.get("title", ""),
                       "desc": page.get("description", ""), "tags": page.get("tags") or [],
                       "subs": 0, "updated": 0, "appid": 0, "banned": False, "visibility": 0}
            if not rec:
                self.root.after(0, self._render_missing, pid)
                return
            info = summarize.analyze(rec, page)
            self.root.after(0, self._render_item, rec, info, page)
        except Exception as exc:                              # 网络问题也要给话说
            self.root.after(0, self._render_error, str(exc))
        finally:
            self.busy = False

    def _render_missing(self, pid):
        self.clear()
        self.write(f"物品 {pid} 什么都取不到：接口没返回详情，页面也读不开（可能已删除/私有）。\n", "muted")
        self.set_status("没取到。")

    def _render_error(self, msg):
        self.clear()
        self.write("出错了：" + msg + "\n", "muted")
        self.set_status("失败，可重试。")

    def _render_item(self, rec, info, page):
        self.clear()
        self.write((info["title"] or "(无标题)") + "\n", "h1")
        self.write(f"ID {rec['id']}｜订阅 {info['subs']:,}｜更新 "
                   f"{_fmt_date(info['updated'])}｜结论 ", "muted")
        self.write(info["verdict"] + "\n", info["verdict"])
        if rec.get("tags"):
            self.write("标签：" + "、".join(rec["tags"]) + "\n", "muted")
        desc = (rec.get("desc") or "").strip()
        self.write("\n原文描述（截 500 字）：\n", "muted")
        self.write((desc[:500] if desc else "（没有描述，只有标题）") + "\n")
        self.write("\n")
        for line in info["lines"]:
            self.write(line.replace("**", "") + "\n")
        if info["incompatible"]:
            self.write("\n不兼容提示（原文）：" + "；".join(info["incompatible"][:2]) + "\n", "muted")
        self.write("\n" + info["show_cmd"] + "\n", "cmd")
        self.set_status("完成。")

    # ---------------------------------------------------------------- 许愿
    def wish_lookup(self):
        """一句中文需求 → 3–5 个带版本读数的模组（和命令行 wish 同一个后端）。"""
        if self.busy:
            return
        text = self.wish_entry.get().strip()
        if not text:
            self.clear()
            self.write("先在「许愿」框里写一句中文需求，例如：想要能自动分类整理仓库物品的\n", "muted")
            return
        appid = self.appid.get().strip() or "108600"
        self.busy = True
        self.set_status("许愿中…（先拆检索词，再逐条过版本闸）")
        threading.Thread(target=self._wish_worker, args=(appid, text), daemon=True).start()

    def _wish_worker(self, appid, text):
        try:
            result = wish.run(appid, text, n=5, save=False)
            self.root.after(0, self._render_wish, result)
        except Exception as exc:                              # 网络/解析问题也要给话说
            self.root.after(0, self._render_error, str(exc))
        finally:
            self.busy = False

    def _render_wish(self, result):
        self.clear()
        if not result.get("ok"):
            self.write((result.get("reason") or "没跑出结果。") + "\n", "muted")
            self.set_status("许愿没成。")
            return
        for line, tag in wish.console_parts(result["console"]):
            self.write(line, tag)
        self.set_status(f"许愿完成：{len(result['gated']['rows'])} 条推荐（版本读数见每条的 · 行）。")

    def show_cached(self):
        appid = self.appid.get().strip() or "108600"
        rows = cache.load(appid)
        self.clear()
        if not rows:
            self.write(f"appid {appid} 还没有本地缓存。\n"
                       "这里只读本地缓存，不会联网抓取。先在有网络时用命令行攒缓存：\n"
                       f"  下载版：WorkshopZh.exe top {appid} --collection <合集ID>\n"
                       f"  源码版：python -m workshop top {appid} --collection <合集ID>\n"
                       "  （要按订阅量看全量热门需另配 STEAM_API_KEY）\n", "muted")
            self.set_status("没有缓存。")
            return
        kw = self.keyword.get().strip().lower()
        if kw:
            rows = [r for r in rows if kw in (r.get("title", "") + r.get("desc", "")).lower()]
        rows.sort(key=lambda r: -int(r.get("subs") or 0))
        self.write(f"appid {appid} · 缓存里 {len(rows)} 条\n\n", "h1")
        for rec in rows[:40]:
            info = summarize.analyze(rec)
            self.write(f"{info['subs']:>9,}  {_fmt_date(info['updated'])}  {rec.get('title','')[:46]}\n")
            self.write(f"           {info['verdict']}｜{info['oneline']}\n", info["verdict"])
        self.set_status("来自本地缓存（不是实时数据）。")


def _fmt_date(ts):
    import time
    if not ts:
        return "未知"
    return time.strftime("%Y-%m-%d", time.localtime(int(ts)))


def run() -> int:
    root = tk.Tk()
    try:
        root.iconbitmap(default="")     # 没图标时静默跳过
    except tk.TclError:
        pass
    App(root)
    root.mainloop()
    return 0
