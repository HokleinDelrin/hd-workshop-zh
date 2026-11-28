# workshop-zh · 工坊助手

**状态（2026-11-22）**：`top` / `show` / `search` / `wish` / `gui` / `hotkey` 六条命令 + 单文件报告；
143 个单测不联网全绿（61 原有 + translate 24 + clipboard 21 + wish 30 + hotkey 许愿行 7）。
**最近更新**：2026-11-22（新增 `wish`：一句中文需求 → 3–5 个带版本适配读数的模组）

## 这是什么

Steam 创意工坊的中文速览小工具（Windows 桌面窗口，双击即用）：把工坊里的英文模组翻成「能看懂的判断」。

- 粘一条工坊链接 → 出**描述全文中文翻译**，末尾压一句「值不值得装」；
- `top` 按订阅量看热门、`search` 按关键词搜、`wish` 写一句中文需求 → 3–5 个带版本读数的模组。

不登录 Steam、不下载模组、不读写游戏目录；纯 Python 标准库（urllib + tkinter），只调 Steam 公开接口
与 DeepSeek 翻译接口。**没有 key 也能用**：查单个模组出原文速览、许愿走本地同义词表。

## 下载

[![最新版](https://img.shields.io/github/v/release/HokleinDelrin/hd-workshop-zh?label=%E6%9C%80%E6%96%B0%E7%89%88&color=2ea44f)](https://github.com/HokleinDelrin/hd-workshop-zh/releases/latest)

**Windows 解压即用**（不用装 Python、不用装依赖）：

| 下载 | 大小 | 内容 |
|---|---|---|
| [workshop-zh-windows-v1.0.0.zip](https://github.com/HokleinDelrin/hd-workshop-zh/releases/download/v1.0.0/workshop-zh-windows-v1.0.0.zip) | 11.7 MB | 解压得到一个 `WorkshopZh\` 文件夹，里面有 `WorkshopZh.exe`（2.47 MB）和 `_internal\` |

> **别只把 exe 拖出来用**：这是 onedir 打包，`_internal\` 是运行库，缺了打不开；要挪位置就整个文件夹一起挪。
> 杀软对 PyInstaller 程序偶发误报，把整个文件夹加白名单即可（源码全在仓库里，可自己打包复现）。

源码运行：Python 3.9+，`python -m workshop gui`；单测 `python -m unittest discover -s tests -t .`。

## 怎么用

1. 解压，双击 **`WorkshopZh.exe`**（不会弹黑窗口；报告与缓存写在 exe 旁边）。
2. 第一行粘工坊链接或 ID，回车 → 下面出中文摘要 + 结论。
3. 第二行改 `游戏 appid`（默认 108600 = 僵尸毁灭工程）+ 关键词，或点「看缓存里的热门」（不需要 key）。
4. 第三行「许愿」写一句中文需求，回车 → 候选模组列表（带版本读数）。
5. 命令行也是同一个 exe：`WorkshopZh.exe show 2313387159` / `WorkshopZh.exe top --appid 108600`。

翻译要 key：设环境变量 `DEEPSEEK_API_KEY`（DeepSeek 开放平台的 key）。没设也能用，只是不出中文翻译。

## 截图与界面说明

![主界面](docs/gui-01-main.png)

- **第一行「粘贴工坊链接或 ID」**：整条 `steamcommunity.com/sharedfiles/filedetails/?id=...` 或纯 ID 都认，回车即查。
- **第二行「游戏 appid / 关键词 / 看缓存里的热门 / 窗口置顶」**：热门榜需要 Steam Web API key 或落到本地的缓存；
  没 key 时按钮退化成「看缓存」，界面上会写明这次数据来自缓存。
- **第三行「许愿」**：一句中文需求 → 拆检索词 → 候选模组，每条都带版本读数（没读到版本就写「未取得」）。
- **下方大片空白是结果区**：翻译段落、热门表格、许愿候选都出在这里，可滚动。

## 这个任务是干什么的

Steam 创意工坊里大量模组只有英文，名字也看不出功能，社区冷门的游戏更不知道装哪个。
这个小工具做三件事：

1. **按订阅量看热门**：`top <appid>`，给出「这个游戏大家都在订什么」，每条一句话说清它改了什么。
2. **查单个模组**：`show <ID 或整条链接>`，粘一个链接就问得出「这是什么、改哪部分、值不值得装」。
3. **按关键词搜**：`search <appid> <关键词>`，只在这款游戏的工坊里筛。

中文策略分两层：

- **`top` / `search` 的表格**：抽可读信息 + 结构化，英文原文标 `[原文]`，不翻译（表格放不下，翻译了也看不过来）。
- **`show` 单条**：主输出是**描述全文的中文翻译**，一段对一段；结论压到末尾 ≤3 行。见下节。

## 翻译（`show`，2026-11-20）

```powershell
python -m workshop show 2313387159                     # 中文全文翻译 + 末尾一行结论
python -m workshop show 2313387159 --no-verdict        # 只看翻译，不要结论
python -m workshop show 2313387159 --raw               # 中文 + 对应原文并排
python -m workshop show 2313387159 --save-demo         # 另存 out/translate-demo-<id>.md
python -m workshop show 2313387159 --no-translate      # 不烧 token，只出原文
```

- 引擎：DeepSeek Chat Completions（`deepseek-chat`），key 取 `DEEPSEEK_API_KEY`，
  没设就读 `~/.dsh/.credentials.yaml` 的 `refs` 段；只加标准库 urllib，不新增依赖。
- 分块：**每次请求 ≤2000 字**，按段落边界装批；单段超长时按句子切开当「续段」，拼回去再合。
- 落盘缓存：`out/translate-cache/<id>-<hash>.json`，同一段原文只烧一次 token（第二次直接命中）。
- 不编：每段带 `@@n@@` 编号发出、按编号回填；编号对不上只重试漏掉的那几段，仍不行就标
  「（这段没译出来，见原文）」，**绝不拿猜的句子顶上**。纯链接/分隔图片段不送模型，原位保留。
- 术语保留英文（B41/B42、Sorting、Item Tweaker、ID 之类），首次出现时括注中文。

不登录 Steam、不下载任何模组、不读写游戏目录，纯 Python 标准库（urllib + tkinter）。

## 许愿（`wish`，2026-11-22）

一句中文需求 → 3–5 个模组，**每条都带版本适配的实测读数**（没有读数就明写「未标注 / 未取得」，不写「应该没问题」）。

```powershell
python -m workshop wish "想要能自动分类整理仓库物品的" --appid 108600        # 默认 5 条
python -m workshop wish "想要更真实的天气" --appid 108600 -n 3
python -m workshop wish "想要中文补全" --appid 108600 --no-llm               # 不烧 token，只用本地词表
python -m workshop wish "想要更多枪械" --appid 108600 --no-report            # 只看屏幕输出
```

四步流水线（`workshop/wish.py`，CLI 与 GUI 共用同一个 `wish.run()`）：

1. **需求解析**：DeepSeek 拆成 3–6 个英文检索词 + 意图（QoL / 内容扩展 / 画面 / 工具 / 汉化），
   并保留「用户原话 → 英文检索词」的对照。没有 key 或调用失败 → 退回 `workshop/zh2en.py`
   的本地同义词表（100 条：sorting / storage / quality of life / map / weapons / translation…），
   正文里写明这次走的是哪条、以及降级原因。
2. **候选召回**：每个检索词查一次，合并去重，按 `subs` 排序取 `n×4` 进候选池。
   有 key 走 `QueryFiles.search_text`；没 key 用本地缓存 / `--collection`，并在输出里写
   「本次候选来自本地缓存/合集，不是实时全量」。
3. **适配闸**：`banned` / `visibility` 过滤 → 读物品页拿 `Required items`（缺的前置补进推荐，
   取不到就明写「缺前置 X」；物品页 429 时写「未读到」，不写「无前置」）→ 版本三档。
4. **输出**：表格 + 逐条读数 + 一段「最省事的装法」，落 `out/wish-<appid>-<yyyyMMdd-HHmm>.md`。

**版本三档怎么判（标签优先，时间只兜底）**：

| 优先级 | 判据 | 档位 |
|---|---|---|
| 1 | 标签写了当前主版本（如 `Build 42`，当前 42） | **适配**；时间只作附注（「最近更新 X 天前」），不进判档 |
| 2 | 标签只有旧主版本（只有 `Build 41`，当前 42） | **可能不适配**，理由写标签，不看时间 |
| 3 | 标签与当前版本互相矛盾（同时写 42 和 43 / 只写 43） | **待观察**，两边读数都列出来 |
| 4 | 没有版本标签 → 才用时间，阈值 **180 天**，措辞「未标注版本；最近更新 X 天前」 | 180 天内 **适配**；更早 **可能不适配** |

读数来源：游戏侧 = `api.steamcmd.net/v1/info/<appid>` 的 `depots.branches.public`
（`buildid` / `timebuildupdated` / `timeupdated`，语义版本取带号分支，当前 PZ 为 `42.21`）；
模组侧 = `time_updated`；标签版本 = 物品 tags 里的 `B41` / `Build 42` / `42.x`。
**缺前置单独一行「缺前置：X」，不混进适配档。** 一分钟前刚更新的模组不会因为「早于游戏构建 59 天」
被降档——早期版本正好错在这里。

**订阅量下限（2026-11-22）**：无版本标签且 `subs < 5000` 的判「少人验证（订阅 N）」，**不进主推荐**，
只列在报告末尾的「参考」段；有标签的一律按标签走，不受订阅量影响。

按 `-n` 给 3 到 5 条；档位优先、订阅量其次。前置模组会以「（前置）名字」单列一条。

GUI 里同一件事：`python -m workshop gui` 第二行「许愿（一句中文需求）」输入框 + 按钮，结果和命令行一样。
**热键小窗（开始菜单那个入口）也有许愿行**：`hotkey` 模式的第二行是「许愿：」输入框 + 按钮，
Enter 直接触发，走同一个 `wish.run(appid, text, n=5, save=False)`，渲染用 `wish.console_parts()`
（三档配色 `wish.TIER_COLORS`，和 `gui.py` 共用一份，别各写一份）。改界面时两个入口都要看一眼。

## 怎么跑

```powershell
cd C:\All\Work\VibeCoding\Softwares&Tools\workshop-zh

# 1) 有 key（推荐）：真·按订阅量排行，支持 --all 翻到底
$env:STEAM_API_KEY = "你的key"
python -m workshop top 108600 --n 20
python -m workshop top 108600 --all --no-page

# 2) 没 key：给合集 ID 或直接给物品 ID（免 key 路径）
python -m workshop top 108600 --collection 2678430129 --n 20
python -m workshop top 108600 --ids 2945221351,3423660713 --n 10

# 3) 查单个（ID 或整条链接都认）
python -m workshop show 2945221351
python -m workshop show "https://steamcommunity.com/sharedfiles/filedetails/?id=2945221351"

# 4) 关键词搜
python -m workshop search 108600 vehicle

# 5) 许愿：一句中文需求 → 3–5 个带版本读数的模组
python -m workshop wish "想要能自动分类整理仓库物品的" --appid 108600 -n 3

# 5) 常驻小窗（可置顶，和 Steam 并排摆着用）
python -m workshop gui

# 6) 全局热键常驻（Ctrl+Alt+W 唤出 520x360 置顶小窗，粘链接回车出结果）
pythonw -m workshop hotkey           # 无控制台；或用 start-workshop-hotkey.cmd
python -m workshop hotkey --check    # 只验热键能否注册（不常驻）
python -m workshop autostart status  # 看 Run 项写了什么（on / off 可改）
```

### 全局热键模式（`hotkey`）

- **剪贴板监听（2026-11-20 新增）**：这一版把「复制链接 → 按热键 → 粘贴 → 回车」压成「复制就出结果」。
  后台每 `clipboard_poll_ms`（默认 300ms）读一次剪贴板文本，**内容变了才解析**，认出
  `steamcommunity.com/sharedfiles/filedetails/?id=…` 或 `…/workshop/filedetails/?id=…`
  （从一大段带链接的文字里也能抠出来）就自动查并弹窗；裸数字、别的站点一律不认。
  同一 ID 在 `clipboard_dedupe_seconds`（默认 600s）内不重复触发；窗口已经开着时只更新内容、不再弹一次。
  关掉的三种方式：`python -m workshop hotkey --no-clipboard`、配置里 `"clipboard": false`、
  或不用 `hotkey` 只跑 `gui`（无监听）。小窗正文第一行会写「已从剪贴板识别：<模组名>」，认错了一眼能看出来。

- **唤出 / 隐藏**：默认 `Ctrl+Alt+W`，再按一次隐藏；Esc 隐藏；失焦**不**自动隐藏（方便先复制结果）。
- **配置**：`%APPDATA%\WorkshopZh\config.json`（首次运行自动生成）。
  键：`hotkey` / `fallback_hotkeys` / `width` / `height` / `autostart` / `topmost`。
  配置的主热键被别的程序占用时，按 `fallback_hotkeys` 顺序自动降级，标题栏与托盘提示会显示**实际生效**的组合。
- **托盘**：图标右键 → 显示小窗 / 退出（退出只能从托盘，关窗只是收起来）。
- **开机自启**：`HKCU\Software\Microsoft\Windows\CurrentVersion\Run` 下的 `WorkshopHotkey` =
  `"...\pythonw.exe" "...\workshop-zh\hotkey-launcher.pyw"`。用 pythonw 避免黑框；
  Run 项没法设工作目录，所以走 `hotkey-launcher.pyw`（自己 chdir 再 `-m workshop`）。
- **验证脚本**：`powershell -ExecutionPolicy Bypass -File verify-hotkey.ps1 [-Toggle] [-Stop]`
  —— 查进程 / Run 项 / 窗口枚举（初始应隐藏）；`-Toggle` 用 PostMessage WM_HOTKEY 走程序自己的切换路径，
  **不注入按键**。

开始菜单里已有「工坊助手」（`%APPDATA%\Microsoft\Windows\Start Menu\Programs\工坊助手.lnk`
→ `C:\All\Software\WorkshopZh\工坊助手.cmd` → `pythonw -m workshop gui`）。

报告落在 `out/workshop-<appid>-<日期>.md`，同时出一份同名 `.html`（双击直接看，样式内嵌）。

### 关于 key

- 只走官方 Web API：`IPublishedFileService/QueryFiles`（`query_type=10`，按总订阅量排序）。
- **不给 key 也能跑**，只是「热门列表」只能从合集/指定 ID 里挑候选，报告会写明覆盖范围。
- key 申请：<https://steamcommunity.com/dev/apikey>（Steam 账号即可）。

## 判据（写死在代码里，可核对）

| 档位 | 判据 |
|---|---|
| 必装 | 订阅 ≥ 100,000；548 天内更新；不依赖前置；不要求 DLC |
| 可选 | 订阅 ≥ 20,000 且 548 天内更新（有前置/要 DLC 也落这档）；或订阅 ≥ 20,000 且三年内更新 |
| 看口味 | 订阅 < 20,000，或四年以上没更新（能不能用取决于游戏版本） |
| 别装 | 被封禁/隐藏；描述写明不兼容且两年未更新；七年以上没更新 |

每条结论后面都会写出「订阅多少、最后更新几号、有没有前置、有没有 DLC、是否标注不兼容」。

## 数据源现状（2026-11-19 实测）

| 接口 | 免 key | 实测结果 |
|---|---|---|
| `ISteamRemoteStorage/GetPublishedFileDetails/v1/` | ✅ | 20 个一批，含 subscriptions / tags / description / time_updated |
| `ISteamRemoteStorage/GetCollectionDetails/v1/` | ✅ | 合集成员 ID 全部拿到（一个合集 44 / 133 / 251 条都试过） |
| `IPublishedFileService/QueryFiles` | ❌ 403 | 必须带 key；带 key 才能「按订阅量排序 + 翻页」 |
| `steamcommunity.com/workshop/browse/...` | ❌ | 匿名 302 到 `/workshop`（登录墙），日本出口 IP 直连与代理都复现 |
| `steamcommunity.com/sharedfiles/filedetails/?id=` | ✅ | 单个物品页可读，用于补「前置物品 / DLC / 不兼容 / 截图数」 |
| `api.steamcmd.net/v1/info/<appid>` | ✅ | **游戏当前版本主通路**：`depots.branches.public` 有 `buildid` / `timebuildupdated` / `timeupdated`，其余分支（`42.19` / `42.21` / `legacy41`）的 `description` 里带语义版本号 |
| `ISteamApps/UpToDateCheck/v1/?appid=&version=0` | ✅ | 200 但只给整型 `required_version=1000` + `up_to_date=false`，**拿不到语义版本**；只当连通性读数 |
| 工坊物品页（`sharedfiles`）请求 UA | ⚠️ | 2026-11-22 起默认 Chrome UA 稳定 **429**；同一时刻 `User-Agent: curl/8.4.0` 200。`steam.fetch_item_page` 已内置 429 换 UA 重试一次 |
| `wish` 的候选召回 | 部分 | 有 key：`QueryFiles.search_text` 逐词查；无 key：本地缓存 / 合集，输出里会写「不是实时全量」 |

## 当前状态 / 待办

- [x] `top` / `show` / `search` / `gui` 四条命令
- [x] 批量 20 一批、失败重试上限 3 次、网络错误给中文提示
- [x] 单文件报告（md + html），按「推荐装 / 可选 / 跳过」分组，每条带 `show <id>` 追问命令
- [x] 35 个单测，离线 fixture，不联网
- [x] `hotkey` 模式：全局热键（ctypes RegisterHotKey）+ 置顶 520x360 小窗 + 托盘（Shell_NotifyIcon）+ 开机自启
- [x] hotkey 另有 26 个离线单测（热键解析、ID 冲突顺延、配置读取、托盘菜单映射、复制格式、无网络不崩、Run 项往返）
- [ ] 免 key 情况下的「全量热门」：目前只能靠合集/指定 ID，覆盖率写进报告
- [ ] `wish` 的带 key 召回（`QueryFiles.search_text` 逐词查）还没实测：本机没有 `STEAM_API_KEY`，
      本次 demo 走的是本地缓存降级路径
- [ ] `wish` 的需求解析依赖 DeepSeek，`--no-llm` 时本地词表只认表里有的词（表外需求会拆不出检索词）
- [ ] 前置关系只认物品页上的「Required items」，描述里口头提到的抓不到

## 文件清单

| 文件 | 作用 |
|---|---|
| `workshop/cli.py` | 四条命令的入口与输出 |
| `workshop/steam.py` | 官方接口调用、批量分批、合集展开、列表页可用性探测 |
| `workshop/parse.py` | 物品页 HTML → 结构化字段（前置 / DLC / 不兼容 / 截图数） |
| `workshop/summarize.py` | 三行摘要 + 四档判定（纯规则） |
| `workshop/report.py` | Markdown / HTML 两个渲染器 |
| `workshop/wish.py` | `wish` 流水线：解析 → 召回 → 适配闸 → 报告；CLI 与 GUI 共用 `run()` |
| `workshop/zh2en.py` | 中文需求 → 英文检索词 + 意图的本地同义词表（100 条，离线兜底） |
| `workshop/version.py` | 游戏当前版本：steamcmd.net / UpToDateCheck 两条通路 + 标签版本解析 |
| `workshop/gui.py` | tkinter 常驻小窗 |
| `workshop/hotkey.py` | 全局热键常驻：隐藏消息窗口 + RegisterHotKey + 托盘 + 置顶唤醒 |
| `workshop/hotkey_view.py` | 纯函数：查一个 ID → 可显示片段 + 复制命令（离线可测） |
| `workshop/accel.py` | 热键字符串 ↔ 修饰键/虚拟键码，HotKey ID 冲突顺延 |
| `workshop/tray.py` | ctypes Shell_NotifyIcon 托盘 + 菜单模型 |
| `workshop/config.py` | `%APPDATA%\WorkshopZh\config.json` 读取与兜底 |
| `workshop/autostart.py` | HKCU Run 项读写（pythonw + hotkey-launcher.pyw） |
| `hotkey-launcher.pyw` | 无控制台启动器（Run 项指这里，自己 chdir） |
| `start-workshop-hotkey.cmd` | 手动起：`start "" pythonw -m workshop hotkey` |
| `verify-hotkey.ps1` | 验收脚本：进程 / Run 项 / 窗口枚举 / 切换路径 |
| `assets/workshop.ico`、`assets/make_icon.py` | 托盘图标与它的生成脚本（Pillow 一次性） |
| `workshop/net.py` | urllib 封装：重试上限、中文错误 |
| `workshop/cache.py` | `out/.cache/appid-*.json` 本地缓存 |
| `tests/` | 61 个离线单测 + fixture |
| `AGENTS.md` | 文档路由表 |
| `LOG.md` | 时间线 |
| `QA.md` | 决策理由 |
