# 更新日志

## v1.0.0 — 2026-11-28（已发布）

首个公开版本。Windows 下载版是 onedir 包 `workshop-zh-windows-v1.0.0.zip`：解压得到 `WorkshopZh\`，里面是 `WorkshopZh.exe` 和 `_internal\`，不用装 Python 或依赖。以下输出路径为源码运行时的相对路径；下载版实际落在 `_internal\out\`。

### 主要能力

- **桌面窗口 + 命令行同一个程序**：双击 `WorkshopZh.exe` 打开 tkinter 小窗；带参数时走命令行，子命令有 `top` / `show` / `search` / `gui` / `wish` / `hotkey` / `autostart` / `cache`（已发布的 v1.0.0 exe 没有顶层 `--version`）。
- **桌面窗口（`gui`）实际能做什么**：第一行粘工坊链接/ID 查单个模组，显示规则摘要 + 结论 + 标签 + **原文描述前 500 字**，**不调用翻译、不显示中文翻译段落**；第二行「看缓存里的热门」**只读本地缓存**并按关键词过滤标题/描述，不联网、不用 key、不显示实时热门榜或全站搜索，全新解压缓存为空时只提示没有本地缓存；第三行许愿走 `wish.run(appid, text, n=5, save=False)`，只有该 appid 已有本地缓存或环境里有 `STEAM_API_KEY` 时才有候选，全新无 key、无缓存时提示候选池为空。
- **`show`（命令行）**：粘工坊链接或 ID，抓取模组详情；有可用 DeepSeek key 时输出描述全文的中文翻译（按段分块、按编号回填、译文落盘缓存），末尾给「值不值得装」的结论；没有可用 key 或 `--no-translate` 时只输出原文。已发布的 v1.0.0 exe 先读环境变量 `DEEPSEEK_API_KEY`，读不到还会兼容读取 `~/.dsh/.credentials.yaml` 的 `refs` 段。
- **`top`**：按订阅量看热门。带 `STEAM_API_KEY` 时走 `IPublishedFileService/QueryFiles` 排序并可 `--all` 翻页；没 key 时只能从工坊合集（`--collection`）、指定 ID（`--ids` / `--ids-file`）或本地缓存拿候选；这些来源都没有时（例如全新解压且无 key）本次副本/网络环境实测退出码 2「没有拿到任何模组」（其他网络环境可能以其他非零码说明）。
- **`search`**：在某款游戏的工坊里按关键词筛；带 key 走服务端 `search_text`，没 key 时在候选集（合集/指定 ID/缓存）里按标题/描述/标签过滤；没有候选来源时本次实测退出码 2「没有匹配的物品」。
- **`wish`**：一句中文需求 → 最多 5 条主推荐（`-n` 目标 3–5；候选不足或没过闸时可能更少甚至没有，前置模组单列），每条带版本适配读数。流水线为需求解析 → 候选召回 → 适配闸 → 报告；设计上需求解析优先用 DeepSeek，没有可用 key、调用失败或 `--no-llm` 时退回 `workshop/zh2en.py` 的本地同义词表（**93 条**，只拆检索词）；候选召回有 key 走 `QueryFiles.search_text`（尚未实测），没 key 只读本地缓存 / `--collection`，没有候选时本次实测退出码 2「候选池是空的」。输出 `out/wish-<appid>-<时间>.md`（下载版 `_internal\out\`）。**已发布 v1.0.0 原码的已知缺陷**：`wish` 只要给了非空 Steam key——环境变量 `STEAM_API_KEY`，或命令行 `wish --key <Steam key>`（旧版 `--key` 优先于环境变量）——`wish.run()` 就会把它（Steam key）误传给 DeepSeek 需求解析（即使同时设置了 `DEEPSEEK_API_KEY` 也一样）→ 鉴权失败后退回本地词表，仍可用但不出 AI 解析结果；环境变量与 `--key` 都不给时旧版的 DeepSeek 解析才可用（key 取 `DEEPSEEK_API_KEY` 或旧兼容凭据文件）。2026-12-21 源码已修，见 Unreleased；已发布 exe 未重建仍带此缺陷。
- **版本适配读数**：优先看模组标签（如 `Build 42` / `B41`）与游戏当前主版本是否对得上，没有标签才用更新时间兜底（相对游戏当前构建 180 天；游戏时间取不到时只要有更新时间就按适配）；无版本标签且订阅量低于 5000 的标为「少人验证」，只进参考段。
- **单文件报告**：`top` / `search` 生成同名的 `.md` 与 `.html`，按「推荐装 / 可选 / 跳过」分组，每条带 `show <id>` 追问命令；`out/.cache/` 做本地缓存（下载版 `_internal\out\.cache\`）。
- **`hotkey` 常驻小窗（仅源码运行设计）**：默认 `Ctrl+Alt+W` 唤出 / 再按隐藏，实际小窗约 520×460（高度受屏幕工作区约束），`Esc` 隐藏，失焦不自动隐藏；剪贴板监听（复制工坊链接自动查，同一 ID 默认 600 秒内不重复触发）；系统托盘图标；配置在 `%APPDATA%\WorkshopZh\config.json`。v1.0.0 源码在 `autostart` 开启时会写 HKCU Run 项（`pythonw.exe` + `hotkey-launcher.pyw`）；已发布 exe 里这个路径是坏的（指向不存在的 `_internal\hotkey-launcher.pyw`），详见下方 Unreleased 与 README「已知限制」。
- **离线单测**：v1.0.0 发布时 143 个，全部用离线 fixture，不联网（`python -m unittest discover -s tests -t .`）。

## Unreleased — 2026-12-21

本次为**源码修复与文档修正**（已修但尚未随 Release 发布）。已发布的 v1.0.0 Windows 包（`workshop-zh-windows-v1.0.0.zip`，12,302,308 B，SHA256 `43ac1d6c5baab3efb7b584f466f560fa13577795c0218cdd0db5e16562a50e84`）**没有重建、没有改动**；tag `v1.0.0` 与 Release 附件保持原样。**已发布 exe 的行为、key 读取顺序与提示文案仍以 v1.0.0 为准，不含以下源码修复。**

### 源码修复

- **版本号**：`workshop/__init__.py` 的 `__version__` 由 `0.1.0` 改为 `1.0.0`，与 tag / Release / 资产文件名一致。该常量此前只在 `workshop/__init__.py` 定义，代码、界面和测试都没有引用它，不影响运行行为。
- **`--version`**：`workshop/cli.py` 新增顶层参数 `--version`（argparse 的 `version` action），源码运行 `python -m workshop --version` 输出 `workshop-zh 1.0.0`。**已发布的 exe 没有重建，不包含这个参数**（实测 `WorkshopZh.exe --version` 退出码 2）。
- **DeepSeek key 不再读私有凭据文件**：`workshop/translate.py` 删除 `~/.dsh/.credentials.yaml` 回退路径与 `CREDENTIALS` 常量；`find_api_key()` 现在只读用户显式设置的环境变量 `DEEPSEEK_API_KEY`；缺 key 的报错与 `workshop/wish.py` 的降级说明不再提及该私有文件。已发布 v1.0.0 exe 仍保留旧回退（先环境变量，再兼容文件）。
- **修复 `wish.run()` 的 Steam key → DeepSeek key 串联缺陷（M9，v1.0.0 原有缺陷）**：`workshop/wish.py` 原先 `key = key if key is not None else os.environ.get("STEAM_API_KEY", "")`（显式 `key=` 入参或环境变量 `STEAM_API_KEY`，旧版 `--key` 解析后作为显式入参优先于环境变量）后写 `parse_request(text, key=... (key or translate.find_api_key()))`——只要给了非空 Steam key（环境变量或命令行 `wish --key <Steam key>`）就会把 Steam key 当 DeepSeek key 发给解析接口（即使同时设了 `DEEPSEEK_API_KEY`）；环境变量与 `--key` 都不给时才走 `find_api_key()`。现改为两把 key 分流：`steam_key`（显式 `key=` 或环境变量）只传给 `recall()`，`deepseek_key = translate.find_api_key()`（只读环境变量 `DEEPSEEK_API_KEY`，不读任何私有文件）只传给 `parse_request()`；`use_llm=False` 时仍传空串。回归测试见下。已发布 v1.0.0 exe 未重建，仍带旧缺陷。
- **`hotkey` 开机自启保护**：
  - `workshop/config.py` 默认 `"autostart": false`；`hotkey.run()` 在未显式传入时按配置（默认不写）；`cli.cmd_hotkey` 不再默认传入 `autostart_enabled=True`（只有配置显式 `true` 才尝试写，`--no-autostart` 强制本次不写）。升级提醒：旧源码版已生成的 `%APPDATA%\WorkshopZh\config.json` 若含 `"autostart": true`，升级后仍按显式开启处理，下次源码 `hotkey` 仍会写有效自启项；要停止后续重写请把配置改为 `false` 或带 `--no-autostart`——它们只阻止以后写入，不会删除已经存在的有效自启项；要让已写入的有效 Run 项停止随 Windows 启动，还需另跑一次 `autostart off`（`autostart off` 只删 Run 值、不改配置）。
  - `workshop/autostart.py`：`build_command()` 在打包运行（`sys.frozen`）或默认 `hotkey-launcher.pyw` 不存在时返回空串；`write_autostart()` / `sync_autostart(True)` 对空命令直接拒绝，不写空值、不覆盖也不删除用户已有的 Run 项；`is_installed()` 在没有有效期望命令时返回 `False`。`cmd_autostart on` 未写入时明确说明仅支持源码运行；`status` / `hotkey --check` 对无可用命令给出提示。
  - 已发布 v1.0.0 exe **不含**这些保护：`autostart on` 与不带 `--no-autostart` 的 `WorkshopZh.exe hotkey` 仍会写坏路径，请勿使用下载版的 `hotkey` 与 `autostart on`（唯一例外：曾误运行过时用 `autostart off` 清理）。
- **GUI 提示文案（源码）**：`workshop/gui.py` 状态栏改为说明「单条是规则摘要 + 结论，不翻译；第二行只读本地缓存；许愿需 Steam key 或已有本地缓存」；缓存为空的提示同时给出下载版 `WorkshopZh.exe top <appid> --collection <合集ID>` 与源码版 `python -m workshop top …` 写法，并说明不会联网抓取。已发布 exe 仍是旧提示文案。
- **测试**：由 143 增至 **155** 个离线单测（全部通过）：新增 `tests/test_cli_version.py` 1 个（`--version` stdout/exit 0/无 stderr）；`tests/test_hotkey.py` 29→36（改默认配置断言为 `autostart=False`，新增 5 个自启保护测试 + 2 个 CLI 默认不强制写自启测试）；`tests/test_translate.py` 24→25（删除旧的“回退读凭据文件”测试，新增“只读显式环境变量”与“忽略私有凭据文件”2 个测试，并加强缺 key 报错检查）；新增 `tests/test_wish_keys.py` 3 个（两 key 同设：`parse_request`/`translate._chat` 收到 `ds-test`、`recall` 收到 `steam-test`；仅 Steam key：不调用 DeepSeek、走本地词表降级不报错；仅 DeepSeek key：走 LLM 解析）。当前模块分布：hotkey 36、translate 25、wish 34、wish_keys 3、clipboard 21、summarize 14、parse 9、cache_net 4、report 4、steam 4、cli_version 1。

### 文档

- **README.md（下载版 CLI 行为按已发布 v1.0.0 exe 实测；桌面窗口/热键按源码、界面控件与现有截图核对，未启动 GUI 做点击实测）**：
  - 明确桌面窗口只有规则摘要 + 结论 + 原文前 500 字，不翻译；第二行按钮只读本地缓存并按关键词过滤，不联网、不用 key、不是“没 key 才退化”；结果区没有翻译段落或实时热门表格。
  - 明确全新解压、两个 key 都不设时只有单条查询（`WorkshopZh.exe show <ID>` CLI 实测；桌面窗口据源码/控件核对）可用；`top` / `search` / `wish` 没有候选来源时本次环境实测退出码 2（其他网络环境可能以其他非零码说明），不产生热门/搜索/许愿结果。
  - 分开写清 `DEEPSEEK_API_KEY`（已发布 exe 先环境变量、再兼容 `~/.dsh/.credentials.yaml`；源码只读环境变量）与 `STEAM_API_KEY`（在线热门/搜索/许愿召回；`top`/`search` 另有 `--collection`、`--ids`/`--ids-file`、本地缓存，`wish` 只有 `--collection` 与本地缓存）。
  - 写明已发布 v1.0.0 exe 的 `wish` 原有 key 串联缺陷：只要给了非空 Steam key（环境变量 `STEAM_API_KEY`，或命令行 `wish --key <Steam key>`；旧版 `--key` 优先于环境变量），就把 Steam key 误传 DeepSeek 解析（无论是否同设 `DEEPSEEK_API_KEY`），鉴权失败退回本地词表；环境变量与 `--key` 都不给时旧版解析才可用。源码 2026-12-21 已修（两把 key 分流）但尚未随 Release 发布。`show` 翻译不受影响。
  - 本地同义词表由误写的 100 条更正为 **93 条**；`wish` 改为“最多 5 条主推荐，`-n` 目标 3–5，候选不足可能更少或没有”；降级原因写明只进保存的 Markdown 报告，命令行/界面只标解析来源 `local`。
  - 扩展 `hotkey` / `autostart` 警告：下载版请勿使用 `hotkey` 与 `autostart on`（唯一例外：曾误运行过时用 `autostart off` 清理），`autostart on` 与普通 `hotkey`（未带 `--no-autostart`）都会写失效自启项；源码修复已标注“已修但尚未随 Release 发布”。补充旧源码配置含 `"autostart": true` 升级后仍按显式开启处理、`autostart off` 只删 Run 值不改配置的提醒。热键小窗尺寸改为约 520×460（高度受工作区约束）。
  - 顶部测试分项改为实测值（发布时 143，当前源码 155 及模块分布）；作者本机路径、内部入口、旧 `WorkshopZh.exe top --appid` 写法已清除；保留 `docs/gui-01-main.png` 截图链接；补显式反馈（GitHub Issues）与系统要求（下载版 Windows 10 / 11 x64；源码 Python 3.9+）。
- 新增 `LICENSE`（MIT，Copyright (c) 2026 HokleinDelrin）。
- 新增本 `CHANGELOG.md`。

### 未改动

- 不重建 exe、不改已发布资产、不改 tag / 已发布附件；Release 仅更新正文说明：已于 2026-12-21 20:57（北京时间）PATCH v1.0.0 Release 的 `body`（附件 `workshop-zh-windows-v1.0.0.zip` 12,302,308 B、SHA256 `43ac1d6c5baab3efb7b584f466f560fa13577795c0218cdd0db5e16562a50e84` 未动）。
- `top` / `show` / `search` / `gui` 的网络取数、报告分组、规则判定等既有业务逻辑未改；上述 GUI 改动仅为提示文案。
