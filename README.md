# workshop-zh · 工坊助手

**状态（2026-12-21）**：当前版本 **v1.0.1**（Windows 包 `workshop-zh-windows-v1.0.1.zip` 于 2026-12-21 构建；旧 v1.0.0 附件保持原样）。`top` / `show` / `search` / `wish` / `gui` / `hotkey` 等子命令 + 单文件报告；
155 个单测不联网全绿（2026-12-21 源码新增 hotkey 自启保护 7 个、translate key 测试净 +1、`--version` 回归 1 个、`wish` key 路由回归 3 个，较发布时 143 增至 155。模块分布：hotkey 36、translate 25、wish 34、wish_keys 3、clipboard 21、summarize 14、parse 9、cache_net 4、report 4、steam 4、cli_version 1）。
**最近更新（v1.0.1，2026-12-21）**：`wish` 的 Steam / DeepSeek key 分流（Steam key 只给召回，需求解析只读 `DEEPSEEK_API_KEY`），修复旧版把非空 Steam key（环境变量或 `wish --key`）误传给 DeepSeek 的问题；翻译 key 只读环境变量 `DEEPSEEK_API_KEY`，不再回退读取 `~/.dsh/.credentials.yaml` 或任何私有凭据文件；`hotkey` / `autostart` 默认不写开机自启，并增加打包运行（frozen）或缺少 launcher 时拒绝生成/写入的防护；新增顶层 `--version`（`workshop-zh 1.0.1`）；校正桌面窗口状态栏与空缓存提示；README / CHANGELOG 按实际行为写实。详见 [CHANGELOG.md](CHANGELOG.md)。

## 这是什么

Steam 创意工坊的中文速览小工具（Windows 桌面窗口 + 命令行）：把工坊里的英文模组整理成「能看懂的判断」。

- `show <链接或 ID>`（以及源码运行的 `hotkey` 热键小窗）→ 出**描述全文中文翻译**（需要环境变量 `DEEPSEEK_API_KEY` 提供可用的 DeepSeek key），末尾压一句「值不值得装」；双击打开的桌面窗口粘链接只出**规则摘要 + 结论 + 原文前 500 字**，不调用翻译。
- `top` 按订阅量看热门、`search` 按关键词搜、`wish` 写一句中文需求 → 最多 5 条主推荐（`-n` 是 3–5 的目标，候选不足或没过闸时可能更少甚至没有；前置模组单列），每条带版本读数。
- 不登录 Steam、不下载模组、不读写游戏目录；纯 Python 标准库（urllib + tkinter），只调 Steam 官方接口/社区页面、`api.steamcmd.net`（游戏版本读数）与 DeepSeek 翻译接口。
- **全新解压、两个 key 都不设时，真正可用的是单条查询原文**：桌面窗口（规则摘要 + 结论 + 原文前 500 字）和 `WorkshopZh.exe show <ID 或链接>`（输出原文并提示没有翻译 key）。不翻译、不显示热门榜或搜索结果、不产生许愿推荐；`wish` 在无 key、无缓存时提示候选池为空并以退出码 2 结束（v1.0.1 隔离副本实测），`top` / `search` 没有候选来源时同样以非零码提示原因。

## 反馈

遇到问题、发现数据源失效或有改进建议，请到 GitHub Issues 反馈：<https://github.com/HokleinDelrin/hd-workshop-zh/issues>。
提问题时请附上：Windows 版本、用的是下载版还是源码版、执行的命令或界面操作、完整报错原文（**不要贴出 API key**）。

## 下载（Windows 下载版）

[![最新版](https://img.shields.io/github/v/release/HokleinDelrin/hd-workshop-zh?label=%E6%9C%80%E6%96%B0%E7%89%88&color=2ea44f)](https://github.com/HokleinDelrin/hd-workshop-zh/releases/latest)

**系统要求**：Windows 10 / 11 x64；解压即用，不用装 Python、不用装依赖。

| 下载 | 大小 | 内容 |
|---|---|---|
| [workshop-zh-windows-v1.0.1.zip](https://github.com/HokleinDelrin/hd-workshop-zh/releases/download/v1.0.1/workshop-zh-windows-v1.0.1.zip) | 11.7 MB（12,258,071 字节） | 解压得到一个 `WorkshopZh\` 文件夹，里面有 `WorkshopZh.exe`（2.47 MB）和 `_internal\` |

- ZIP SHA256：`16b078e1c5e64b9de4fa8f5e3ace339d87226630b262a9da3b0cbef64b28e467`（产物目录同时提供 `workshop-zh-windows-v1.0.1.zip.sha256`）。
- 解压后 `WorkshopZh.exe --version` 应输出 `workshop-zh 1.0.1`。

> **别只把 exe 拖出来用**：这是 onedir 打包，`_internal\` 是运行库，缺了打不开；要挪位置就整个文件夹一起挪。
> 杀软对 PyInstaller 程序偶发误报，把整个文件夹加白名单即可（源码全在仓库里，可自己打包复现）。
> 报告和缓存写在 `_internal\out\`（首次用到时自动创建）。普通双击桌面窗口不会写开机自启项；v1.0.1 的打包版不会写入开机自启（`autostart on` / `hotkey` 的自启防护见「已知限制」）。
> 旧 **v1.0.0** 的附件（`workshop-zh-windows-v1.0.0.zip`）保持原样；它存在的 `wish` key 串联、私有凭据回退、打包版自启坏路径、无 `--version` 等问题均已在 v1.0.1 修复，详见 [CHANGELOG.md](CHANGELOG.md)。

要自己跑源码或改代码，接着看「怎么用（下载版）」和「源码开发」两节。

## 怎么用（下载版）

1. 把 zip 整个解压，双击 **`WorkshopZh.exe`**（默认打开桌面窗口，不会弹黑窗口；报告与缓存写在 `_internal\out\`）。
2. 第一行粘工坊链接或 ID，回车 → 桌面窗口显示：标题、订阅/更新/结论、标签、**原文描述（截 500 字）**、规则摘要行、不兼容提示（原文）与追问命令。**桌面窗口不调用翻译、不显示中文翻译段落。**
   要看**描述全文中文翻译 + 结论**，用命令行 `WorkshopZh.exe show <ID 或链接>`：v1.0.1 只从环境变量 `DEEPSEEK_API_KEY` 读取 DeepSeek key，**不再读取 `~/.dsh/.credentials.yaml` 或任何私有凭据文件**；没有设置（或为空白）时只出原文并提示没有翻译用的 key。
3. 第二行填 `游戏 appid`（默认 108600 = 僵尸毁灭工程）和可选 `关键词`，点「**看缓存里的热门**」：**只读本地缓存**（`_internal\out\.cache`）并按关键词过滤标题/描述，**不联网、不使用 key、也不是实时排行**。全新解压缓存为空，这里只会提示还没有本地缓存，并给出下载版 `WorkshopZh.exe top <appid> --collection <合集ID>` 与源码版 `python -m workshop top …` 两种攒缓存的写法。
4. 第三行「许愿」写一句中文需求，回车 → 只有**已有候选来源**时才出候选：该 appid 已有本地缓存（桌面窗口只读本地缓存），或环境里有 `STEAM_API_KEY` 走在线召回（带 key 召回尚未实测；无 key 且无缓存的全新副本会直接提示候选池为空）。全新解压且无 key、无缓存时不出推荐。v1.0.1 的两把 key 各走各的：Steam key（环境变量 `STEAM_API_KEY`，或命令行 `wish --key <Steam key>`）只给候选召回；需求解析只用环境变量 `DEEPSEEK_API_KEY`，不会再把 Steam key 当 DeepSeek key 发出去。桌面窗口的许愿结果也不是翻译段落。
5. 命令行也是同一个 exe，子命令与 `WorkshopZh.exe --help` 一致（`top` / `show` / `search` / `gui` / `wish` / `hotkey` / `autostart` / `cache`）：

   ```powershell
   WorkshopZh.exe --version
   WorkshopZh.exe --help
   WorkshopZh.exe show 2313387159
   WorkshopZh.exe top 108600 --n 20
   WorkshopZh.exe search 108600 vehicle
   WorkshopZh.exe wish "想要能自动分类整理仓库物品的" --appid 108600 -n 3
   WorkshopZh.exe gui
   ```

   - **版本与帮助（v1.0.1 隔离副本实测）**：`--version` 退出码 0、stdout `workshop-zh 1.0.1`、stderr 空；`--help` 退出码 0，usage 带 `[--version]` 并列出全部 8 个子命令；`show --help`、`wish --help` 退出码 0。
   - **全新解压、无 key、无缓存的 `wish`（v1.0.1 隔离副本实测）**：退出码 **2**，stdout「候选池是空的……」，stderr 显示需求解析降级到本地词表（4 个检索词）；在隔离 HOME 放入伪造的 `~/.dsh/.credentials.yaml` 且不设任何 key 时结果相同，本地假代理监听到的外连请求为 **0**——证明没有读取该私有文件、也没有发起 DeepSeek 请求。
   - **Steam Web API key**（`STEAM_API_KEY`，或 `wish --key <Steam key>`）控制在线热门、搜索与许愿召回：带 key 才能用 `QueryFiles` 按订阅量排序翻页。不设时 `top`、`search` 可从 `--collection` 工坊合集、`--ids`/`--ids-file` 指定 ID 或本地缓存拿候选；`wish` 只支持 `--collection`、本地缓存或显式 `--key`/环境变量 Steam key 的在线召回，**没有 `--ids`/`--ids-file`**。没有候选来源时命令以非零码说明原因。
   - **DeepSeek key**（`DEEPSEEK_API_KEY`）：控制 `show` 的中文翻译与 `wish` 的需求解析。v1.0.1 起只读环境变量；没有可用 key 时 `show` 只出原文，`wish` 的需求解析退回本地同义词表（只完成拆词，不提供候选）。桌面窗口的摘要与结论不依赖任何 key。

## 截图与界面说明

![主界面](docs/gui-01-main.png)

- **第一行「粘贴工坊链接或 ID」**：整条 `steamcommunity.com/sharedfiles/filedetails/?id=...` 或纯 ID 都认，回车即查；桌面窗口显示规则摘要 + 结论 + 原文前 500 字，不调用翻译。
- **第二行「游戏 appid / 关键词 / 看缓存里的热门 / 窗口置顶」**：按钮**只读本地缓存**，关键词只用来过滤缓存里的标题/描述；不联网、不用 key、不显示实时热门榜（不是“没 key 才退化”）。缓存为空时提示还没有本地缓存，并给出下载版/源码版命令行写法。
- **第三行「许愿」**：一句中文需求 → 本地词表或 DeepSeek 拆检索词 → 候选模组（需该 appid 已有本地缓存或已配置 `STEAM_API_KEY`），每条带版本读数（没读到就写「未取得」）；全新无 key、无缓存时提示候选池为空。DeepSeek 解析只读 `DEEPSEEK_API_KEY`，Steam key 只用于召回。
- **下方大片空白是结果区**：显示单条查询的规则摘要与原文截断、缓存列表、许愿结果，可滚动；**不显示中文翻译段落，也没有实时热门表格或全站搜索按钮**。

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

- 引擎：DeepSeek Chat Completions（`deepseek-chat`），只加标准库 urllib，不新增依赖。
- **key 从哪来**：v1.0.1 起只读环境变量 `DEEPSEEK_API_KEY`，**不再读取 `~/.dsh/.credentials.yaml` 或任何私有凭据文件**；环境变量没设或为空白时，`show` 只出原文并提示没有翻译用的 key。旧 v1.0.0 包曾兼容读取该私有文件，v1.0.1 已移除。
- 分块：**每次请求 ≤2000 字**，按段落边界装批；单段超长时按句子切开当「续段」，拼回去再合。
- 落盘缓存：`out/translate-cache/<id>-<hash>.json`，同一段原文只烧一次 token（第二次直接命中）。这是源码运行的相对路径；下载版落在 `_internal\out\translate-cache\`。
- 不编：每段带 `@@n@@` 编号发出、按编号回填；编号对不上只重试漏掉的那几段，仍不行就标
  「（这段没译出来，见原文）」，**绝不拿猜的句子顶上**。纯链接/分隔图片段不送模型，原位保留。
- 术语保留英文（B41/B42、Sorting、Item Tweaker、ID 之类），首次出现时括注中文。

不登录 Steam、不下载任何模组、不读写游戏目录，纯 Python 标准库（urllib + tkinter）。

## 许愿（`wish`，2026-11-22）

一句中文需求 → 最多 5 条主推荐（`-n` 是 3–5 的目标；候选不足或没过闸时可能更少甚至没有，前置模组单列），**每条都带版本适配的实测读数**（没有读数就明写「未标注 / 未取得」，不写「应该没问题」）。

```powershell
python -m workshop wish "想要能自动分类整理仓库物品的" --appid 108600        # 默认目标 5 条
python -m workshop wish "想要更真实的天气" --appid 108600 -n 3
python -m workshop wish "想要中文补全" --appid 108600 --no-llm               # 不烧 token，只用本地词表拆词
python -m workshop wish "想要更多枪械" --appid 108600 --no-report            # 只看屏幕输出
```

四步流水线（`workshop/wish.py`，CLI 与 GUI 共用同一个 `wish.run()`）：

1. **需求解析**：DeepSeek 拆成 3–6 个英文检索词 + 意图（QoL / 内容扩展 / 画面 / 工具 / 汉化），
   并保留「用户原话 → 英文检索词」的对照。解析只用环境变量 `DEEPSEEK_API_KEY` 提供的 DeepSeek key；
   没有可用 key 或调用失败 → 退回 `workshop/zh2en.py` 的本地同义词表（**93 条**：sorting / storage / quality of life / map / weapons / translation…）。
   走哪条会标在**解析来源**上：保存的 Markdown 报告里会写出降级原因（`plan["note"]`）；命令行屏幕只打印
   `解析（local｜意图 …）` 和检索词，不打印原因；桌面窗口 / 热键小窗 `save=False` 不落报告，只显示解析来源为 `local`。
2. **候选召回**：每个检索词查一次，合并去重，按 `subs` 排序取 `n×4` 进候选池。
   有 Steam key（环境变量 `STEAM_API_KEY` 或命令行 `wish --key <Steam key>`）走 `QueryFiles.search_text`；没 key 用本地缓存 / `--collection`。Steam key 只用于召回，不会传给 DeepSeek。命令行会标明候选来源（降级时显示
   「本地缓存/合集（降级，非实时全量）」），完整召回说明与缺口写进保存的 Markdown 报告。
   没有 key 且没有缓存/合集时召回为空，`wish.run()` 返回失败原因（候选池是空的），CLI 退出码 2、桌面窗口不出推荐。
3. **适配闸**：`banned` / `visibility` 过滤 → 读物品页拿 `Required items`（缺的前置补进推荐，
   取不到就明写「缺前置 X」；物品页 429 时写「未读到」，不写「无前置」）→ 版本三档。
4. **输出**：表格 + 逐条读数 + 一段「最省事的装法」，源码运行落 `out/wish-<appid>-<yyyyMMdd-HHmm>.md`；下载版落 `_internal\out\wish-<appid>-<yyyyMMdd-HHmm>.md`。

**版本三档怎么判（标签优先，时间只兜底）**：

| 优先级 | 判据 | 档位 |
|---|---|---|
| 1 | 标签写了当前主版本（如 `Build 42`，当前 42） | **适配**；时间只作附注（「最近更新 X 天前」），不进判档 |
| 2 | 标签只有旧主版本（只有 `Build 41`，当前 42） | **可能不适配**，理由写标签，不看时间 |
| 3 | 标签与当前版本互相矛盾（同时写 42 和 43 / 只写 43） | **待观察**，两边读数都列出来 |
| 4 | 没有版本标签 → 才用时间，阈值 **180 天**，措辞「未标注版本；最近更新 X 天前」 | 180 天内 **适配**；更早 **可能不适配** |

这里的 180 天是模组 `time_updated` 相对**游戏当前构建时间**的差；游戏侧时间取不到时，只要有更新时间就按「适配」（没有相对基准）。

读数来源：游戏侧 = `api.steamcmd.net/v1/info/<appid>` 的 `depots.branches.public`
（`buildid` / `timebuildupdated` / `timeupdated`，语义版本取带号分支，当前 PZ 为 `42.21`）；
模组侧 = `time_updated`；标签版本 = 物品 tags 里的 `B41` / `Build 42` / `42.x`。
**缺前置单独一行「缺前置：X」，不混进适配档。** 一分钟前刚更新的模组不会因为「早于游戏构建 59 天」
被降档——早期版本正好错在这里。

**订阅量下限（2026-11-22）**：无版本标签且 `subs < 5000` 的判「少人验证（订阅 N）」，**不进主推荐**，
只列在报告末尾的「参考」段；游戏主版本读数可用时，有标签的一律按标签走，不受订阅量影响（游戏版本没取到时有标签也会按未标注处理，订阅 < 5000 同样进参考段）。

按 `-n` 给 3 到 5 条**目标**；档位优先、订阅量其次，候选不足或没过闸时可能更少甚至没有。前置模组会以「（前置）名字」单列一条。

GUI 里同一件事（同一后端，但 GUI 不传合集、`save=False`，候选只来自本地缓存或环境里的 `STEAM_API_KEY`）：`python -m workshop gui` 第三行「许愿（一句中文需求）」输入框 + 按钮，结果区渲染同一份 console 文本；全新无 key、无缓存时会提示候选池为空，不出推荐。
**热键小窗（`hotkey` 模式，仅源码运行）也有许愿行**：`hotkey` 模式的第二行是「许愿：」输入框 + 按钮，
Enter 直接触发，走同一个 `wish.run(appid, text, n=5, save=False)`，渲染用 `wish.console_parts()`
（三档配色 `wish.TIER_COLORS`，和 `gui.py` 共用一份，别各写一份）。改界面时两个入口都要看一眼。

## 源码开发

**系统要求**：Windows 10 / 11 x64 + Python 3.9+（运行只用标准库；`assets/make_icon.py` 重新生成图标时才需要 Pillow）。

```powershell
cd <仓库目录>          # git clone 下来的 hd-workshop-zh 目录；下面的相对路径都相对仓库根

python -m workshop --version    # 源码版本：workshop-zh 1.0.1
python -m workshop --help

# 1) 有 STEAM_API_KEY（推荐）：真·按订阅量排行，支持 --all 翻到底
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

# 5) 许愿：一句中文需求 → 最多 5 条主推荐（-n 目标 3–5，候选不足可能更少或没有）
python -m workshop wish "想要能自动分类整理仓库物品的" --appid 108600 -n 3

# 6) 常驻小窗（可置顶，和 Steam 并排摆着用；许愿需已有缓存或 STEAM_API_KEY）
python -m workshop gui

# 7) 全局热键常驻（Ctrl+Alt+W 唤出约 520×460 置顶小窗，高度受屏幕工作区约束；粘链接回车出结果）
pythonw -m workshop hotkey           # 无控制台；默认不写开机自启；或用仓库里的 start-workshop-hotkey.cmd
python -m workshop hotkey --check    # 只验热键能否注册（不常驻）
python -m workshop autostart status  # 看 Run 项写了什么（默认未写；on 需显式执行，仅源码运行）
```

单测：`python -m unittest discover -s tests -t .`（155 个，离线 fixture，不联网）。

> 上面 `pythonw -m workshop hotkey` / `autostart` 是源码运行方式。v1.0.1 打包版已带自启防护：默认不写自启，frozen 或缺少 launcher 时 `build_command()` 返回空、`autostart on` 不会写入注册表（详见「已知限制」）；热键 / 托盘 / 剪贴板界面仍只按源码方式使用，本版未启动 GUI/hotkey 做运行时测试。

### 全局热键模式（`hotkey`，源码运行）

- **剪贴板监听（2026-11-20 新增）**：这一版把「复制链接 → 按热键 → 粘贴 → 回车」压成「复制就出结果」。
  后台每 `clipboard_poll_ms`（默认 300ms）读一次剪贴板文本，**内容变了才解析**，认出
  `steamcommunity.com/sharedfiles/filedetails/?id=…` 或 `…/workshop/filedetails/?id=…`
  （从一大段带链接的文字里也能抠出来）就自动查并弹窗；裸数字、别的站点一律不认。
  同一 ID 在 `clipboard_dedupe_seconds`（默认 600s）内不重复触发；窗口已经开着时只更新内容、不再弹一次。
  关掉的三种方式：`python -m workshop hotkey --no-clipboard`、配置里 `"clipboard": false`、
  或不用 `hotkey` 只跑 `gui`（无监听）。小窗正文第一行会写「已从剪贴板识别：<模组名>」，认错了一眼能看出来。

- **唤出 / 隐藏**：默认 `Ctrl+Alt+W`，再按一次隐藏；Esc 隐藏；失焦**不**自动隐藏（方便先复制结果）。
- **配置**：`%APPDATA%\WorkshopZh\config.json`（首次运行 `hotkey` 时自动生成）。
  键：`hotkey` / `fallback_hotkeys` / `width` / `height` / `autostart` / `topmost`；`autostart` 默认 `false`。
  配置的主热键被别的程序占用时，按 `fallback_hotkeys` 顺序自动降级，标题栏与托盘提示会显示**实际生效**的组合。
- **托盘**：图标右键 → 显示小窗 / 退出（退出只能从托盘，关窗只是收起来）。
- **开机自启（仅源码运行；默认不写）**：只有显式执行 `python -m workshop autostart on` 或配置里 `"autostart": true` 才尝试写。写了就是 `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` 下的 `WorkshopHotkey` = `"<当前 Python 旁边的 pythonw.exe>" "<仓库目录>\hotkey-launcher.pyw"`（由 `workshop/autostart.py` 按本机位置生成）。用 pythonw 避免黑框；Run 项没法设工作目录，所以走 `hotkey-launcher.pyw`（自己 chdir 再 `-m workshop`）。`--no-autostart` 强制本次不写；`autostart off` 删除该值。v1.0.1 起，打包运行（`sys.frozen`）或默认 launcher 文件不存在时 `build_command()` 返回空串，`write_autostart()` / `sync_autostart(True)` 不写注册表、不覆盖也不删除已有的 Run 项。**升级提醒**：旧源码版已生成的 `%APPDATA%\WorkshopZh\config.json` 若含 `"autostart": true`，升级后仍会按显式开启处理，下次源码 `hotkey` 仍会写有效自启项；要停止后续重写请把该配置改为 `false` 或每次带 `--no-autostart`——它们只阻止以后写入，**不会删除已经存在的有效自启项**，要让已写入的有效 Run 项停止随 Windows 启动，还需另跑一次 `autostart off`（`autostart off` 只删注册表 Run 值、不改配置文件）。
- **验证脚本**：在仓库目录跑 `powershell -ExecutionPolicy Bypass -File verify-hotkey.ps1 [-Toggle] [-Stop]`
  —— 查进程 / Run 项 / 窗口枚举（初始应隐藏）；`-Toggle` 用 PostMessage WM_HOTKEY 走程序自己的切换路径，
  **不注入按键**。

**下载版（v1.0.1）的 `hotkey` / `autostart`**：打包版不会写开机自启。隔离副本实测 `WorkshopZh.exe autostart status` 输出 `路径应为：（无：当前运行方式不支持源码自启）`、`状态：未生效`（Run 项未写）；`autostart on` 在打包版没有可用命令时直接拒绝并说明仅支持源码运行，不碰注册表。`hotkey` 子命令的热键 / 托盘 / 剪贴板界面仍只按源码方式设计和验证，本版未启动 hotkey/GUI 做运行时测试；普通使用请用桌面窗口或命令行。若旧 v1.0.0 曾写入失效的 `WorkshopHotkey` 值，可在任意可用版本执行 `WorkshopZh.exe autostart off` 删除该值。下载版没有附带开始菜单快捷方式；需要的话请自己建快捷方式（普通桌面窗口指向 `WorkshopZh.exe`；源码热键模式指向 `pythonw.exe` + 仓库里的 `hotkey-launcher.pyw`）。

报告落在 `out/workshop-<appid>-<日期>.md`，同时出一份同名 `.html`（双击直接看，样式内嵌）。源码运行写在仓库根目录下的 `out\`；下载版写在 `_internal\out\`。

### 关于 key

- **Steam Web API key（`STEAM_API_KEY` 或 `wish --key <Steam key>`）**：只走官方 Web API `IPublishedFileService/QueryFiles`（`query_type=10`，按总订阅量排序）。带 key 才能在线看全量热门、服务端搜索和 `wish` 的 `QueryFiles.search_text` 召回（带 key 召回未实测）。`wish` 的 Steam key（环境变量或显式 `--key`，显式优先）只用于候选召回，不会传给 DeepSeek。
- **没有 Steam key 时要有候选来源才能跑 `top` / `search` / `wish`**：`top` / `search` 可从 `--collection`、`--ids` / `--ids-file` 或本地缓存拿候选；`wish` 只支持 `--collection` 与本地缓存。没有 key 且没有这些候选来源时，三条命令返回非零码并提示没有候选（v1.0.1 隔离副本实测 `wish` 退出码 2、候选池为空；`top` / `search` 本次未联网复测），不是“照样能用”；桌面窗口的「看缓存里的热门」只读本地缓存，新装为空时不出任何热门。
- **DeepSeek key（`DEEPSEEK_API_KEY`）**：v1.0.1 起 `translate.find_api_key()` 只读环境变量 `DEEPSEEK_API_KEY`（`strip()` 后为空视作未设），不再读取 `~/.dsh/.credentials.yaml` 等私有凭据文件。没有可用 key 时 `show` 只出原文；`wish` 的需求解析退回本地词表（只拆词，仍需要候选来源）。桌面窗口的摘要与结论不依赖任何 key。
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

## 已知限制

- **桌面窗口不是“什么都能在线查”**：双击打开的窗口里，第一行只做单条查询并显示**规则摘要 + 结论 + 原文前 500 字**（不调用翻译、不显示中文翻译段落）；第二行「看缓存里的热门」**只读本地缓存**并按关键词过滤标题/描述，不联网、不用 key、没有实时热门榜或全站搜索；第三行许愿只在已有本地缓存或环境里有 `STEAM_API_KEY` 时才有候选。**全新解压且无 key 时，桌面窗口只有单条查询有结果**；GUI 取数逻辑本身只有规则摘要 + 只读本地缓存（源码已把空缓存提示改为同时给出 `WorkshopZh.exe top …` 与 `python -m workshop top …`，本版未启动 GUI 做运行时点击实测，依据源码/界面控件与现有截图）。
- **全新解压、两个 key 都不设时，`wish`/`top`/`search` 没有结果**：v1.0.1 隔离副本实测 `wish` 退出码 2、stdout「候选池是空的」、stderr 显示需求解析降级到本地词表（4 个检索词）；`show` 只输出原文并注明没有翻译 key（按既有源码与离线单测，本次未联网复测）。`top` / `search` 本次未联网复测，按既有逻辑在没有候选来源时同样以非零码提示没有候选（退出码随环境可能是 1 或 2）。
- **没有 Steam Web API key 时没有「全量热门」**：`QueryFiles` 免 key 返回 403；`top` / `search` 只能从工坊合集（`--collection`）、指定 ID（`--ids` / `--ids-file`）或本地缓存里找候选，报告会写明覆盖范围；`search` 没 key 时是在候选集里按标题/描述/标签过滤。`wish` 只支持 `--collection`、本地缓存，或显式 `--key`/环境变量 Steam key 的在线召回，不支持 `--ids` / `--ids-file`；召回为空时 `wish.run()` 返回「候选池是空的」，本次实测 CLI 退出码 2。
- **`wish` 的带 key 召回还没实测**：有 key 时走 `QueryFiles.search_text` 逐词查，但发布时本机没有 `STEAM_API_KEY`，demo 走的是本地缓存 / 合集降级路径；没 key 时输出会标「本地缓存/合集（降级，非实时全量）」（完整召回说明在保存的 Markdown 报告里）。本版只对 `wish` 的 key 分流做了无网络 mock 回归测试与无 key 隔离副本探针，没有用真实 Steam/DeepSeek key 发请求。
- **DeepSeek key 只读环境变量**：v1.0.1 的 `translate.find_api_key()` 只读 `DEEPSEEK_API_KEY`，不再兼容 `~/.dsh/.credentials.yaml`（旧 v1.0.0 的行为已移除）。没有可用 key 时：`show` / 热键小窗只出原文；`wish` 的需求解析退回 `workshop/zh2en.py` 的本地同义词表（**93 条**），只负责拆检索词，不能单独产生候选，表外需求可能拆不出检索词。降级原因写在保存的 Markdown 报告中；命令行屏幕只显示解析来源 `local`，桌面窗口 / 热键小窗 `save=False` 也不打印原因。
- **`wish` 的条数是目标不是保证**：`-n` 被夹在 3–5，但候选不足或没过闸时可能少于 3 条甚至 0 条（控制台会写「候选池里没有过闸的条目」）；补前置还可能额外插入「（前置）」行。
- **前置关系只认物品页的 `Required items`**：模组描述里口头提到的前置抓不到；物品页 429 等读不到时写「未读到」，不写「无前置」。
- **版本适配只是读数规则，不是可用性保证**：游戏侧读 `api.steamcmd.net` 等通路，取不到就写「未取得 / 未标注」，不猜；时间兜底是相对游戏当前构建的 180 天，游戏时间取不到时只要有更新时间就按适配；无版本标签且订阅量低于 5000 的只进「参考」段（游戏主版本读不到时，有标签也按未标注处理）。
- **数据源现状（见上表）**：`IPublishedFileService/QueryFiles` 免 key 403；工坊列表页匿名 302 到登录墙；工坊物品页 2026-11-22 起默认 Chrome UA 稳定 429，`steam.fetch_item_page` 已内置换 `curl/8.4.0` UA 重试一次；`ISteamApps/UpToDateCheck` 只给整型版本，拿不到语义版本。
- **`hotkey` / `autostart`**：热键 / 托盘 / 剪贴板仍只按源码运行设计，本版构建只做了非 GUI 探针（`autostart status` 显示无可用源码自启路径、Run 项未写；`--version` / `--help` 等），**未启动 GUI、hotkey 或写入注册表**。v1.0.1 默认不写开机自启；打包运行（`sys.frozen`）或默认 launcher 不存在时 `autostart on` / `hotkey` 自启同步拒绝写入、不覆盖/删除已有 Run 项。**旧源码配置提醒**：旧源码版已生成的 `%APPDATA%\WorkshopZh\config.json` 若含 `"autostart": true`，升级后仍按显式开启处理，下次源码 `hotkey` 仍会写有效自启项；要停止后续重写请把配置改为 `false` 或每次带 `--no-autostart`——它们只阻止以后写入，**不会删除已经存在的有效自启项**，要让已写入的有效 Run 项停止随 Windows 启动，还需另跑一次 `autostart off`（只删 Run 值、不改配置）。若旧 v1.0.0 曾写入失效的 `WorkshopHotkey`，用 `WorkshopZh.exe autostart off` 删除。
- **版本与测试范围**：v1.0.1 于 2026-12-21 用 `workshop_zh.spec` + PyInstaller 6.22.3 重建 Windows onedir 包，内含上述源码修复与 `--version`；旧 v1.0.0 附件未重建、仍带旧缺陷。本次只验证了非 GUI CLI 探针（`--version`、`--help`、子命令帮助、`autostart status`、隔离无 key `wish`），**未实测** GUI 点击/首屏、hotkey/托盘/剪贴板、真实注册表写入、带真实 DeepSeek/Steam key 的翻译与召回、真实下载/解压后联网功能；未在 Windows 10 或 Python 3.9 实机验证。

## 文件清单

| 文件 | 作用 |
|---|---|
| `workshop/cli.py` | 命令行入口：`top` / `show` / `search` / `gui` / `wish` / `hotkey` / `autostart` / `cache` 子命令与输出，顶层 `--version` |
| `workshop/steam.py` | 官方接口调用、批量分批、合集展开、列表页可用性探测 |
| `workshop/parse.py` | 物品页 HTML → 结构化字段（前置 / DLC / 不兼容 / 截图数） |
| `workshop/summarize.py` | 三行摘要 + 四档判定（纯规则） |
| `workshop/report.py` | Markdown / HTML 两个渲染器 |
| `workshop/wish.py` | `wish` 流水线：解析 → 召回 → 适配闸 → 报告；Steam/DeepSeek key 分流；CLI 与 GUI 共用 `run()` |
| `workshop/zh2en.py` | 中文需求 → 英文检索词 + 意图的本地同义词表（93 条，离线兜底，只拆词不召回） |
| `workshop/version.py` | 游戏当前版本：steamcmd.net / UpToDateCheck 两条通路 + 标签版本解析 |
| `workshop/gui.py` | tkinter 常驻小窗：单条规则摘要 + 只读本地缓存 + 许愿（不翻译） |
| `workshop/hotkey.py` | 全局热键常驻：隐藏消息窗口 + RegisterHotKey + 托盘 + 置顶唤醒（源码运行） |
| `workshop/hotkey_view.py` | 纯函数：查一个 ID → 可显示片段 + 复制命令（离线可测） |
| `workshop/accel.py` | 热键字符串 ↔ 修饰键/虚拟键码，HotKey ID 冲突顺延 |
| `workshop/tray.py` | ctypes Shell_NotifyIcon 托盘 + 菜单模型 |
| `workshop/config.py` | `%APPDATA%\WorkshopZh\config.json` 读取与兜底（`autostart` 默认 `false`） |
| `workshop/autostart.py` | HKCU Run 项读写（仅源码；默认不写，打包运行/缺 hotkey-launcher.pyw 时拒绝生成与写入） |
| `hotkey-launcher.pyw` | 无控制台启动器（源码热键 Run 项指这里，自己 chdir） |
| `start-workshop-hotkey.cmd` | 手动起：`start "" pythonw -m workshop hotkey` |
| `verify-hotkey.ps1` | 验收脚本：进程 / Run 项 / 窗口枚举 / 切换路径 |
| `assets/workshop.ico`、`assets/make_icon.py` | 托盘图标与它的生成脚本（Pillow 一次性） |
| `workshop/net.py` | urllib 封装：重试上限、中文错误 |
| `workshop/cache.py` | `out/.cache/appid-*.json` 本地缓存（下载版在 `_internal\out\.cache\`） |
| `tests/` | 155 个离线单测 + fixture（不联网） |
| `run_workshop.py` | 打包入口：不带参数默认进 `gui`，带参数转给命令行 |
| `hide_console.py`、`workshop_zh.spec` | PyInstaller 打包配置与隐藏自身控制台的 runtime hook |
| `CHANGELOG.md` | 版本与变更记录 |
| `LICENSE` | MIT 许可证 |
