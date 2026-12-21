# 更新日志

## v1.0.1 — 2026-12-21（已发布）

Windows 下载版重建：`workshop-zh-windows-v1.0.1.zip`（12,258,071 字节，SHA256 `16b078e1c5e64b9de4fa8f5e3ace339d87226630b262a9da3b0cbef64b28e467`）。解压结构沿用 `WorkshopZh\WorkshopZh.exe` + `_internal\`，onedir，不用装 Python 或依赖。旧 v1.0.0 附件（`workshop-zh-windows-v1.0.0.zip`）保持原样、未重建。

### 修复与变更

- **`wish` 的 Steam / DeepSeek key 分流**：`workshop/wish.py` 的 `run()` 现在把两个来源分开——Steam key（环境变量 `STEAM_API_KEY` 或命令行 `wish --key <Steam key>`，显式 `--key` 优先）只传给 `recall()` 做在线召回；需求解析只取 `translate.find_api_key()`（即环境变量 `DEEPSEEK_API_KEY`）传给 `parse_request()`，`--no-llm` 时不读取也不使用 DeepSeek key。修复 v1.0.0 原有缺陷：旧版只要收到非空 Steam key（环境变量或 `wish --key`）就会把它误当 DeepSeek key 发给解析接口（即使同时设了 `DEEPSEEK_API_KEY`），鉴权失败后退回本地词表、不出 AI 解析。新增 `tests/test_wish_keys.py` 3 个离线回归测试：两 key 同设时解析用 `ds-test`、召回用 `steam-test`；仅 Steam key 时不调用 DeepSeek、走本地词表降级；仅 DeepSeek key 时走 LLM 解析。
- **DeepSeek key 只读 `DEEPSEEK_API_KEY`，不再回退私有凭据文件**：`workshop/translate.py` 删除 `CREDENTIALS = Path.home()/".dsh"/".credentials.yaml"` 及文件解析，`find_api_key()` 只读环境变量（`strip()` 后为空视作未设）；缺 key 的报错只提示设 `DEEPSEEK_API_KEY`，`workshop/wish.py` 的降级说明不再提及该私有文件。v1.0.0 旧包曾先读环境变量、读不到再兼容读 `~/.dsh/.credentials.yaml` 的 `refs` 段，v1.0.1 已移除。
- **`hotkey` / `autostart` 安全防护**：
  - `workshop/config.py` 默认 `"autostart": false`；`hotkey.run()` 未显式传入时按配置（默认不写）；`cli.cmd_hotkey` 不再默认强制 `autostart_enabled=True`（只有配置显式 `true` 才尝试写，`--no-autostart` 强制本次不写）。
  - `workshop/autostart.py`：`build_command()` 在打包运行（`sys.frozen`）或默认 `hotkey-launcher.pyw` 不存在时返回空串；`write_autostart()` / `sync_autostart(True)` 对空命令直接拒绝，不写空值、不覆盖也不删除用户已有的 Run 项；`is_installed()` 在没有有效期望命令时返回 `False`。`autostart on` 未写入时说明仅源码运行支持；`status` / `hotkey --check` 对无可用命令给出提示。v1.0.1 打包版 `autostart status` 实测输出 `路径应为：（无：当前运行方式不支持源码自启）`、`状态：未生效`，不会再把 v1.0.0 那条指向不存在 `_internal\hotkey-launcher.pyw` 的坏命令写进 HKCU Run。
  - 升级提醒：旧源码版已生成的 `%APPDATA%\WorkshopZh\config.json` 若含 `"autostart": true`，升级后仍按显式开启处理，下次源码 `hotkey` 仍会写有效自启项；要停止后续重写请把配置改为 `false` 或每次带 `--no-autostart`——它们只阻止以后写入，**不会删除已经存在的有效自启项**；要让已写入的有效 Run 项停止随 Windows 启动，还需另跑一次 `autostart off`（只删 Run 值、不改配置）。若旧 v1.0.0 曾写入失效的 `WorkshopHotkey`，可用 `WorkshopZh.exe autostart off` 删除。
- **顶层 `--version`**：`workshop/cli.py` 新增 argparse `version` action；`workshop/__init__.py` 的 `__version__` 升为 `1.0.1`。`WorkshopZh.exe --version`（及源码 `python -m workshop --version`）输出 `workshop-zh 1.0.1`、退出码 0；`--help` 的 usage 带 `[--version]`。v1.0.0 旧包没有该参数。
- **GUI 提示文案校正**：`workshop/gui.py` 状态栏改为「粘链接或 ID 查单个（规则摘要 + 结论，不翻译）；第二行只读本地缓存；许愿需 Steam key 或已有本地缓存」；缓存为空的提示同时给出下载版 `WorkshopZh.exe top <appid> --collection <合集ID>` 与源码版 `python -m workshop top …`，并说明只读本地缓存不会联网抓取（桌面窗口的实际行为仍是单条规则摘要 + 只读本地缓存，不含在线热门/全站搜索/全文翻译）。
- **文档写实**：README 区分桌面窗口（规则摘要 + 只读缓存，无翻译/在线热门/搜索）、CLI `show` 全文翻译、`top`/`search`/`wish` 的 key 与候选来源；本地同义词表更正为 93 条；`wish` 改为「最多 5 条主推荐，`-n` 目标 3–5，候选不足可能更少或没有」；校准实测/未测口径（GUI/热键未启动，CLI 探针为隔离副本实测）；补 MIT `LICENSE`、反馈渠道（GitHub Issues）与系统要求。

### 构建与验证

- 使用仓库 `workshop_zh.spec` 与 PyInstaller 6.22.3（Python 3.11.9 x64）构建 Windows onedir：`WorkshopZh.exe`（2,586,227 B）+ `_internal\`，解包 985 文件 / 28,329,456 B；zip 共 986 项（1 目录项 + 985 文件），顶层唯一 `WorkshopZh/`，`testzip()` 通过。
- 解包 exe 非 GUI 隔离探针（临时副本；把用户目录与 AppData 相关环境变量 `USERPROFILE`、`HOME`、`APPDATA`、`LOCALAPPDATA` 分别指向临时目录；移除两个 API key 环境变量；本地假代理监听；不启动 GUI/hotkey、不写注册表、不联网）：`--version` rc 0 / stdout `workshop-zh 1.0.1` / stderr 空；`--help` rc 0 且含 `[--version]` 与全部 8 个子命令；`show --help`、`wish --help` rc 0；`autostart status` rc 0 / 无可用源码自启路径 / Run 项未写；无 key 无缓存 `wish … --no-report` rc 2、stdout「候选池是空的……」、stderr 显示需求解析降级到本地词表（4 个检索词），即使隔离的伪造用户目录下放入 `~/.dsh/.credentials.yaml` 也**没有**外连（假代理命中 0），证明未读取该私有文件。探针只在临时副本产生 `_internal\out\.cache`，副本已清理。
- **未实测**：真实 GUI 点击/首屏、hotkey/托盘/剪贴板、真实注册表写入、带真实 DeepSeek/Steam key 的翻译与 `wish` 召回、`top`/`search` 联网；`top`/`search`/`gui`/`hotkey` 界面与联网逻辑沿用既有代码。

### 离线单测

- 由 143 增至 **155** 个，全部通过（`python -B -m unittest discover -s tests -t .`，Python 3.11.9）：`tests/test_hotkey.py` 29→36（默认 `autostart=False` 断言 + 5 个自启保护 + 2 个 CLI 不强制写自启）；`tests/test_translate.py` 24→25（只读显式环境变量、忽略私有凭据文件、缺 key 报错检查）；新增 `tests/test_cli_version.py` 1 个（`--version` 输出 `workshop-zh 1.0.1`、rc 0、无 stderr）；新增 `tests/test_wish_keys.py` 3 个（见上）。
- 模块分布：hotkey 36、translate 25、wish 34、wish_keys 3、clipboard 21、summarize 14、parse 9、cache_net 4、report 4、steam 4、cli_version 1。

## v1.0.0 — 2026-11-28（已发布）

首个公开版本。Windows 下载版是 onedir 包 `workshop-zh-windows-v1.0.0.zip`：解压得到 `WorkshopZh\`，里面是 `WorkshopZh.exe` 和 `_internal\`，不用装 Python 或依赖。以下输出路径为源码运行时的相对路径；下载版实际落在 `_internal\out\`。

### 主要能力

- **桌面窗口 + 命令行同一个程序**：双击 `WorkshopZh.exe` 打开 tkinter 小窗；带参数时走命令行，子命令有 `top` / `show` / `search` / `gui` / `wish` / `hotkey` / `autostart` / `cache`（已发布的 v1.0.0 exe 没有顶层 `--version`）。
- **桌面窗口（`gui`）实际能做什么**：第一行粘工坊链接/ID 查单个模组，显示规则摘要 + 结论 + 标签 + **原文描述前 500 字**，**不调用翻译、不显示中文翻译段落**；第二行「看缓存里的热门」**只读本地缓存**并按关键词过滤标题/描述，不联网、不用 key、不显示实时热门榜或全站搜索，全新解压缓存为空时只提示没有本地缓存；第三行许愿走 `wish.run(appid, text, n=5, save=False)`，只有该 appid 已有本地缓存或环境里有 `STEAM_API_KEY` 时才有候选，全新无 key、无缓存时提示候选池为空。
- **`show`（命令行）**：粘工坊链接或 ID，抓取模组详情；有可用 DeepSeek key 时输出描述全文的中文翻译（按段分块、按编号回填、译文落盘缓存），末尾给「值不值得装」的结论；没有可用 key 或 `--no-translate` 时只输出原文。已发布的 v1.0.0 exe 先读环境变量 `DEEPSEEK_API_KEY`，读不到还会兼容读取 `~/.dsh/.credentials.yaml` 的 `refs` 段。
- **`top`**：按订阅量看热门。带 `STEAM_API_KEY` 时走 `IPublishedFileService/QueryFiles` 排序并可 `--all` 翻页；没 key 时只能从工坊合集（`--collection`）、指定 ID（`--ids` / `--ids-file`）或本地缓存拿候选；这些来源都没有时（例如全新解压且无 key）本次副本/网络环境实测退出码 2「没有拿到任何模组」（其他网络环境可能以其他非零码说明）。
- **`search`**：在某款游戏的工坊里按关键词筛；带 key 走服务端 `search_text`，没 key 时在候选集（合集/指定 ID/缓存）里按标题/描述/标签过滤；没有候选来源时本次实测退出码 2「没有匹配的物品」。
- **`wish`**：一句中文需求 → 最多 5 条主推荐（`-n` 目标 3–5；候选不足或没过闸时可能更少甚至没有，前置模组单列），每条带版本适配读数。流水线为需求解析 → 候选召回 → 适配闸 → 报告；设计上需求解析优先用 DeepSeek，没有可用 key、调用失败或 `--no-llm` 时退回 `workshop/zh2en.py` 的本地同义词表（**93 条**，只拆检索词）；候选召回有 key 走 `QueryFiles.search_text`（尚未实测），没 key 只读本地缓存 / `--collection`，没有候选时本次实测退出码 2「候选池是空的」。输出 `out/wish-<appid>-<时间>.md`（下载版 `_internal\out\`）。**v1.0.0 原码的已知缺陷（v1.0.1 已修复）**：`wish` 只要给了非空 Steam key——环境变量 `STEAM_API_KEY`，或命令行 `wish --key <Steam key>`（旧版 `--key` 优先于环境变量）——`wish.run()` 就会把它（Steam key）误传给 DeepSeek 需求解析（即使同时设置了 `DEEPSEEK_API_KEY` 也一样）→ 鉴权失败后退回本地词表，仍可用但不出 AI 解析结果；环境变量与 `--key` 都不给时旧版的 DeepSeek 解析才可用（key 取 `DEEPSEEK_API_KEY` 或旧兼容凭据文件）。v1.0.0 的 exe 未重建，仍带此缺陷；修复见 v1.0.1。
- **版本适配读数**：优先看模组标签（如 `Build 42` / `B41`）与游戏当前主版本是否对得上，没有标签才用更新时间兜底（相对游戏当前构建 180 天；游戏时间取不到时只要有更新时间就按适配）；无版本标签且订阅量低于 5000 的标为「少人验证」，只进参考段。
- **单文件报告**：`top` / `search` 生成同名的 `.md` 与 `.html`，按「推荐装 / 可选 / 跳过」分组，每条带 `show <id>` 追问命令；`out/.cache/` 做本地缓存（下载版 `_internal\out\.cache\`）。
- **`hotkey` 常驻小窗（仅源码运行设计）**：默认 `Ctrl+Alt+W` 唤出 / 再按隐藏，实际小窗约 520×460（高度受屏幕工作区约束），`Esc` 隐藏，失焦不自动隐藏；剪贴板监听（复制工坊链接自动查，同一 ID 默认 600 秒内不重复触发）；系统托盘图标；配置在 `%APPDATA%\WorkshopZh\config.json`。v1.0.0 源码在 `autostart` 开启时会写 HKCU Run 项（`pythonw.exe` + `hotkey-launcher.pyw`）；v1.0.0 的 exe 里这个路径是坏的（指向不存在的 `_internal\hotkey-launcher.pyw`），修复见 v1.0.1 与 README「已知限制」。
- **离线单测**：v1.0.0 发布时 143 个，全部用离线 fixture，不联网（`python -m unittest discover -s tests -t .`）。
