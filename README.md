# workshop-zh · 工坊助手

**状态（2026-12-21）**：当前版本 **v1.0.0**；已发布的 Windows 包仍是 2026-11-28 构建的原包。`top` / `show` / `search` / `wish` / `gui` / `hotkey` 等子命令 + 单文件报告；
155 个单测不联网全绿（发布时 143；2026-12-21 源码新增 hotkey 自启保护 7 个、translate key 测试净 +1、新增 `--version` 回归 1 个、`wish` key 路由回归 3 个 → 155。模块分布：hotkey 36、translate 25、wish 34、wish_keys 3、clipboard 21、summarize 14、parse 9、cache_net 4、report 4、steam 4、cli_version 1）。
**最近更新（均为源码修复，已修但尚未随 Release 发布；已发布 v1.0.0 zip 未重建）**：版本元数据 `0.1.0`→`1.0.0` 并新增源码 `--version`；DeepSeek key 只读用户显式环境变量 `DEEPSEEK_API_KEY`（不再读取 `~/.dsh` 私有凭据文件）；**修复 `wish.run()` 在设置 `STEAM_API_KEY` 时把 Steam key 误当 DeepSeek key 传给需求解析的 v1.0.0 原有缺陷**（现在 Steam key 只给召回，DeepSeek 解析只读 `DEEPSEEK_API_KEY`）；`hotkey` 默认不写开机自启，打包运行或缺少 `hotkey-launcher.pyw` 时拒绝写入；桌面窗口提示文案校正；README 按已发布 exe 的 CLI 实测与 GUI 源码/控件核对修订，新增 LICENSE 与 CHANGELOG。详见 [CHANGELOG.md](CHANGELOG.md)。

## 这是什么

Steam 创意工坊的中文速览小工具（Windows 桌面窗口 + 命令行）：把工坊里的英文模组整理成「能看懂的判断」。

- `show <链接或 ID>`（以及源码运行的 `hotkey` 热键小窗）→ 出**描述全文中文翻译**（需要可用的 DeepSeek key），末尾压一句「值不值得装」；双击打开的桌面窗口粘链接只出**规则摘要 + 结论 + 原文前 500 字**，不调用翻译。
- `top` 按订阅量看热门、`search` 按关键词搜、`wish` 写一句中文需求 → 最多 5 条主推荐（`-n` 是 3–5 的目标，候选不足或没过闸时可能更少甚至没有；前置模组单列），每条带版本读数。
- 不登录 Steam、不下载模组、不读写游戏目录；纯 Python 标准库（urllib + tkinter），只调 Steam 官方接口/社区页面、`api.steamcmd.net`（游戏版本读数）与 DeepSeek 翻译接口。
- **全新解压、两个 key 都不设时，真正可用的是单条查询原文**：桌面窗口（规则摘要 + 结论 + 原文前 500 字）和 `WorkshopZh.exe show <ID 或链接>`（输出原文并提示没有翻译 key）。不翻译、不显示热门榜或搜索结果、不产生许愿推荐；`top` / `search` / `wish` 在没有 key 且没有候选来源时会以非零码提示没有候选。

## 反馈

遇到问题、发现数据源失效或有改进建议，请到 GitHub Issues 反馈：<https://github.com/HokleinDelrin/hd-workshop-zh/issues>。
提问题时请附上：Windows 版本、用的是下载版还是源码版、执行的命令或界面操作、完整报错原文（**不要贴出 API key**）。

## 下载（Windows 下载版）

[![最新版](https://img.shields.io/github/v/release/HokleinDelrin/hd-workshop-zh?label=%E6%9C%80%E6%96%B0%E7%89%88&color=2ea44f)](https://github.com/HokleinDelrin/hd-workshop-zh/releases/latest)

**系统要求**：Windows 10 / 11 x64；解压即用，不用装 Python、不用装依赖。

| 下载 | 大小 | 内容 |
|---|---|---|
| [workshop-zh-windows-v1.0.0.zip](https://github.com/HokleinDelrin/hd-workshop-zh/releases/download/v1.0.0/workshop-zh-windows-v1.0.0.zip) | 11.7 MB | 解压得到一个 `WorkshopZh\` 文件夹，里面有 `WorkshopZh.exe`（2.47 MB）和 `_internal\` |

> **别只把 exe 拖出来用**：这是 onedir 打包，`_internal\` 是运行库，缺了打不开；要挪位置就整个文件夹一起挪。
> 杀软对 PyInstaller 程序偶发误报，把整个文件夹加白名单即可（源码全在仓库里，可自己打包复现）。
> 报告和缓存写在 `_internal\out\`（首次用到时自动创建）。普通双击桌面窗口不会写开机自启项；下载版请勿使用 `hotkey` / `autostart on`（唯一例外：曾误运行过时用 `autostart off` 清理；见「已知限制」）。

要自己跑源码或改代码，接着看「怎么用（下载版）」和「源码开发」两节。**下面下载版的 CLI 行为以已发布 v1.0.0 zip 的实测为准；桌面窗口/热键为源码、界面控件与现有截图核对（本次未启动 GUI 做点击实测）；标着“源码已修”的改动不在这个 zip 里。**

## 怎么用（下载版）

1. 把 zip 整个解压，双击 **`WorkshopZh.exe`**（默认打开桌面窗口，不会弹黑窗口；报告与缓存写在 `_internal\out\`）。
2. 第一行粘工坊链接或 ID，回车 → 桌面窗口显示：标题、订阅/更新/结论、标签、**原文描述（截 500 字）**、规则摘要行、不兼容提示（原文）与追问命令。**桌面窗口不调用翻译、不显示中文翻译段落。**
   要看**描述全文中文翻译 + 结论**，用命令行 `WorkshopZh.exe show <ID 或链接>`：已发布 exe 先读环境变量 `DEEPSEEK_API_KEY`，读不到还会兼容读 `~/.dsh/.credentials.yaml` 的 `refs` 段（旧配置兼容，普通新用户不需要这个文件）；两处都没有可用 key 时只出原文并提示没有翻译 key。源码版 2026-12-21 起只读环境变量，不再读这个文件（尚未随 Release 发布）。
3. 第二行填 `游戏 appid`（默认 108600 = 僵尸毁灭工程）和可选 `关键词`，点「**看缓存里的热门**」：**只读本地缓存**（`_internal\out\.cache`）并按关键词过滤标题/描述，**不联网、不使用 key、也不是实时排行**。全新解压缓存为空，这里只会提示还没有本地缓存（已发布 exe 里的提示仍是旧文案 `python -m workshop top …`，下载用户请用下面的命令行写法攒缓存）。
4. 第三行「许愿」写一句中文需求，回车 → 只有**已有候选来源**时才出候选：该 appid 已有本地缓存（桌面窗口只读本地缓存），或环境里有 `STEAM_API_KEY` 走在线召回（带 key 召回尚未实测；无 key 且无缓存的全新副本会直接提示候选池为空）。全新解压且无 key、无缓存时不出推荐。**已发布 v1.0.0 exe 的 `wish` 还有原有缺陷**：只要给了非空 Steam key（设置了环境变量 `STEAM_API_KEY`，或命令行显式传 `wish --key <Steam key>`；旧版 `--key` 优先于环境变量），需求解析就会把 Steam key 误当 DeepSeek key（即使同时设了 `DEEPSEEK_API_KEY`），鉴权失败后退回本地词表——仍可继续走本地拆词/Steam 召回，但不出 AI 解析结果；环境变量与 `--key` 都不给时旧 exe 的 DeepSeek 解析才可用。源码 2026-12-21 已修，尚未随 Release 发布（详见「已知限制」）。桌面窗口的许愿结果也不是翻译段落。
5. 命令行也是同一个 exe，子命令与解包后的 `WorkshopZh.exe --help` 一致（`top` / `show` / `search` / `gui` / `wish` / `hotkey` / `autostart` / `cache`）：

   ```powershell
   WorkshopZh.exe --help
   WorkshopZh.exe show 2313387159
   WorkshopZh.exe top 108600 --n 20
   WorkshopZh.exe search 108600 vehicle
   WorkshopZh.exe wish "想要能自动分类整理仓库物品的" --appid 108600 -n 3
   WorkshopZh.exe gui
   ```

   - **全新解压、无 key 的 CLI 实测（本次副本/网络环境）**：`WorkshopZh.exe show 2313387159`（可加 `--no-translate --no-verdict`）退出码 0，能拿到单个模组（Better Sorting）的元数据与原文；同环境下 `top 108600 --n 20`、`search 108600 vehicle`、`wish "想要能自动分类整理仓库物品的" --appid 108600 -n 3` 均退出码 **2**（分别提示「没有拿到任何模组」「没有匹配『vehicle』的物品」「候选池是空的」）。其他网络环境可能以其他非零码给出说明。
   - **Steam Web API key**（`STEAM_API_KEY`）控制在线热门、搜索与许愿召回：带 key 才能用 `QueryFiles` 按订阅量排序翻页。不设时 `top`、`search` 可从 `--collection` 工坊合集、`--ids`/`--ids-file` 指定 ID 或本地缓存拿候选；`wish` 只支持 `--collection` 与本地缓存，**没有 `--ids`/`--ids-file`**。没有候选来源时命令以非零码说明原因。
   - **DeepSeek key**（`DEEPSEEK_API_KEY`）：控制 `show` 的中文翻译；对 `wish` 的需求解析，源码 2026-12-21 起只在环境变量 `DEEPSEEK_API_KEY` 里取（Steam key 只给召回，两把 key 不混用）。**已发布 v1.0.0 exe 的 `wish` 有 v1.0.0 原有缺陷**：只要给了非空 Steam key（环境变量 `STEAM_API_KEY`，或命令行 `wish --key <Steam key>`；旧版 `--key` 优先于环境变量），就会把 Steam key 误当 DeepSeek key 发给解析接口（无论是否同时设 `DEEPSEEK_API_KEY`）→ 鉴权失败退回本地同义词表，仍可用但不出 AI 解析结果；环境变量与 `--key` 都不给时，旧 exe 的 `wish` 才走 DeepSeek（key 取 `DEEPSEEK_API_KEY`，或已发布 exe 兼容的旧凭据文件）。没有可用 key 时 `show` 只出原文；`wish` 的本地词表只完成拆词，不提供候选。桌面窗口的摘要与结论不依赖任何 key。
   - **`--version` 与 2026-12-21 源码修复不在已发布 exe 里**：v1.0.0 zip 是 2026-11-28 构建、未重建（实测 `WorkshopZh.exe --version` 不支持，退出码 2）。`hotkey` / `autostart` 子命令虽在帮助里，下载版请勿使用（清理旧坏项的唯一例外是 `autostart off`；见「已知限制」）。

本节以后出现的 `python -m workshop ...` 都是**源码运行**写法；下载版把 `python -m workshop` 换成 `WorkshopZh.exe` 即可，前提是对应子命令/参数在下载版里存在。源码版与已发布 exe 在 DeepSeek key 读取与 `wish` 解析的 key 路由、`hotkey` 自启保护、GUI 提示文案上已有差异（源码已修、尚未随 Release 发布），逐项见 [CHANGELOG.md](CHANGELOG.md)。

## 截图与界面说明

![主界面](docs/gui-01-main.png)

- **第一行「粘贴工坊链接或 ID」**：整条 `steamcommunity.com/sharedfiles/filedetails/?id=...` 或纯 ID 都认，回车即查；桌面窗口显示规则摘要 + 结论 + 原文前 500 字，不调用翻译。
- **第二行「游戏 appid / 关键词 / 看缓存里的热门 / 窗口置顶」**：按钮**只读本地缓存**，关键词只用来过滤缓存里的标题/描述；不联网、不用 key、不显示实时热门榜（不是“没 key 才退化”）。缓存为空时只提示没有本地缓存。
- **第三行「许愿」**：一句中文需求 → 本地词表或 DeepSeek 拆检索词 → 候选模组（需该 appid 已有本地缓存或已配置 `STEAM_API_KEY`），每条带版本读数（没读到就写「未取得」）；全新无 key、无缓存时提示候选池为空。**已发布 v1.0.0 exe 的原有缺陷**：只要给了非空 Steam key（环境变量 `STEAM_API_KEY`，或命令行 `wish --key <Steam key>`；旧版 `--key` 优先于环境变量），它会把 Steam key 误传给 DeepSeek 解析（同时设 `DEEPSEEK_API_KEY` 也一样），于是退回本地词表、不出 AI 解析；环境变量与 `--key` 都不给时旧 exe 的 DeepSeek 解析才可用。源码 2026-12-21 已修，尚未随 Release 发布（见「已知限制」）。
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
- **key 从哪来**：已发布 v1.0.0 exe 先读环境变量 `DEEPSEEK_API_KEY`，读不到再兼容读 `~/.dsh/.credentials.yaml` 的 `refs` 段；**源码版 2026-12-21 起只读环境变量 `DEEPSEEK_API_KEY`，不再读取任何私有凭据文件**（已修，尚未随 Release 发布）。只有所有可用来源都没有 key 时，`show` 才只出原文并提示没有翻译 key。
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

> **版本差异（已发布 v1.0.0 exe 的原有缺陷）**：旧 exe 的 `wish.run()` 只要收到非空 Steam key——环境变量 `STEAM_API_KEY`，或命令行 `wish --key <Steam key>`（旧版 `--key` 优先于环境变量）——就会把 Steam key 误当 DeepSeek key 传给需求解析（即使同时设置了 `DEEPSEEK_API_KEY` 也一样）；真实调用会鉴权失败并退回本地词表——仍能继续拆词/召回，但不出 AI 解析结果。环境变量 `STEAM_API_KEY` 与命令行 `--key` 都不给时，旧 exe 的 DeepSeek 解析才可用（key 取 `DEEPSEEK_API_KEY` 或旧兼容凭据文件）。**源码 2026-12-21 已修：Steam key（显式 `key=` 或环境变量）只传给召回，需求解析只用 `DEEPSEEK_API_KEY`（只读环境变量）；已修但尚未随 Release 发布。** 以下 1–4 描述源码版行为。

1. **需求解析**：DeepSeek 拆成 3–6 个英文检索词 + 意图（QoL / 内容扩展 / 画面 / 工具 / 汉化），
   并保留「用户原话 → 英文检索词」的对照。没有可用 DeepSeek key 或调用失败 → 退回 `workshop/zh2en.py`
   的本地同义词表（**93 条**：sorting / storage / quality of life / map / weapons / translation…）。
   走哪条会标在**解析来源**上：保存的 Markdown 报告里会写出降级原因（`plan["note"]`）；命令行屏幕只打印
   `解析（local｜意图 …）` 和检索词，不打印原因；桌面窗口 / 热键小窗 `save=False` 不落报告，只显示解析来源为 `local`。
2. **候选召回**：每个检索词查一次，合并去重，按 `subs` 排序取 `n×4` 进候选池。
   有 key 走 `QueryFiles.search_text`；没 key 用本地缓存 / `--collection`。命令行会标明候选来源（降级时显示
   「本地缓存/合集（降级，非实时全量）」），完整召回说明与缺口写进保存的 Markdown 报告。
   没有 key 且没有缓存/合集时召回为空，`wish.run()` 返回失败原因（候选池是空的）；本次实测 CLI 退出码 2（其他网络环境可能以其他非零码说明），桌面窗口不出推荐。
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

python -m workshop --version    # 源码版本：workshop-zh 1.0.0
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

单测：`python -m unittest discover -s tests -t .`（155 个，离线 fixture，不联网；发布时 143，新增/调整见 CHANGELOG）。

> 上面 `pythonw -m workshop hotkey` / `autostart` 是源码运行方式；下载版 exe 的 `hotkey` / `autostart` 子命令虽在 `--help` 里，但**已发布 exe 仍会写出坏的自启项，请勿使用**（见「已知限制」）。源码 2026-12-21 的保护已修但尚未随 Release 发布。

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
- **开机自启（仅源码运行；默认不写）**：只有显式执行 `python -m workshop autostart on` 或配置里 `"autostart": true` 才尝试写。写了就是 `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` 下的 `WorkshopHotkey` = `"<当前 Python 旁边的 pythonw.exe>" "<仓库目录>\hotkey-launcher.pyw"`（由 `workshop/autostart.py` 按本机位置生成）。用 pythonw 避免黑框；Run 项没法设工作目录，所以走 `hotkey-launcher.pyw`（自己 chdir 再 `-m workshop`）。`--no-autostart` 强制本次不写；`autostart off` 删除该值。源码 2026-12-21 起，打包运行（`sys.frozen`）或默认 launcher 文件不存在时 `build_command()` 返回空串，`write_autostart()` / `sync_autostart(True)` 不写注册表、不覆盖也不删除已有的 Run 项（此修复尚未随 Release 发布）。**升级提醒**：旧源码版已生成的 `%APPDATA%\WorkshopZh\config.json` 若含 `"autostart": true`，升级后仍会按显式开启处理，下次源码 `hotkey` 仍会写有效自启项；要停止后续重写请把该配置改为 `false` 或每次带 `--no-autostart`——它们只阻止以后写入，**不会删除已经存在的有效自启项**，要让已写入的有效 Run 项停止随 Windows 启动，还需另跑一次 `autostart off`（`autostart off` 只删注册表 Run 值、不改配置文件）。
- **验证脚本**：在仓库目录跑 `powershell -ExecutionPolicy Bypass -File verify-hotkey.ps1 [-Toggle] [-Stop]`
  —— 查进程 / Run 项 / 窗口枚举（初始应隐藏）；`-Toggle` 用 PostMessage WM_HOTKEY 走程序自己的切换路径，
  **不注入按键**。

**下载版请勿使用 `hotkey` 与 `autostart on`（唯一例外：曾误运行过时用 `autostart off` 清理）**：热键 / 自启只按源码运行设计，打包版没有适配。实测 `WorkshopZh.exe autostart status` 给出的命令指向包内不存在的 `_internal\hotkey-launcher.pyw`；`WorkshopZh.exe autostart on` 和**不带 `--no-autostart` 的 `WorkshopZh.exe hotkey` 都会把 `WorkshopHotkey` 写成这条失效命令**。普通双击桌面窗口不会写自启项。若曾运行过，可用 `WorkshopZh.exe autostart off` 删除该值。需要全局热键 / 开机自启请按上面的源码方式运行。下载版没有附带开始菜单快捷方式；需要的话请自己建快捷方式（普通桌面窗口指向 `WorkshopZh.exe`；源码热键模式指向 `pythonw.exe` + 仓库里的 `hotkey-launcher.pyw`）。

报告落在 `out/workshop-<appid>-<日期>.md`，同时出一份同名 `.html`（双击直接看，样式内嵌）。源码运行写在仓库根目录下的 `out\`；下载版写在 `_internal\out\`。

### 关于 key

- **Steam Web API key（`STEAM_API_KEY`）**：只走官方 Web API `IPublishedFileService/QueryFiles`（`query_type=10`，按总订阅量排序）。带 key 才能在线看全量热门、服务端搜索和 `wish` 的 `QueryFiles.search_text` 召回（带 key 召回未实测）。
- **没有 `STEAM_API_KEY` 时要有候选来源才能跑 `top` / `search` / `wish`**：`top` / `search` 可从 `--collection`、`--ids` / `--ids-file` 或本地缓存拿候选；`wish` 只支持 `--collection` 与本地缓存。没有 key 且没有这些候选来源时，三条命令返回非零码并提示没有候选（全新解压无 key 在本次环境实测均退出码 2，其他网络环境可能以其他非零码说明），不是“照样能用”；桌面窗口的「看缓存里的热门」只读本地缓存，新装为空时不出任何热门。
- **DeepSeek key（`DEEPSEEK_API_KEY`）**：已发布 exe 先读环境变量，读不到兼容读 `~/.dsh/.credentials.yaml` 的 `refs` 段；源码版 2026-12-21 起只读环境变量（已修，尚未随 Release 发布）。`show` 在没有任何可用 DeepSeek key 时只出原文；`wish` 的 DeepSeek 需求解析在源码版只认环境变量 `DEEPSEEK_API_KEY`——没有可用 key 或调用失败才退回本地词表（只拆词，仍需要候选来源）。**已发布 v1.0.0 exe 的 `wish` 还有一个原有缺陷**：只要给了非空 Steam key（环境变量 `STEAM_API_KEY`，或命令行 `wish --key <Steam key>`；旧版 `--key` 优先于环境变量），就会把 Steam key 误当 DeepSeek key（同时设 `DEEPSEEK_API_KEY` 也一样），导致鉴权失败退回本地词表、不出 AI 解析；环境变量与 `--key` 都不给时，旧 exe 的 DeepSeek 解析才可用。源码已修（Steam key 只给召回、解析只用 `DEEPSEEK_API_KEY`），尚未随 Release 发布。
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

- **下载版桌面窗口不是“什么都能在线查”**：双击打开的窗口里，第一行只做单条查询并显示**规则摘要 + 结论 + 原文前 500 字**（不调用翻译、不显示中文翻译段落）；第二行「看缓存里的热门」**只读本地缓存**并按关键词过滤标题/描述，不联网、不用 key、没有实时热门榜或全站搜索；第三行许愿只在已有本地缓存或环境里有 `STEAM_API_KEY` 时才有候选。**全新解压且无 key 时，桌面窗口只有单条查询有结果**（源码版 GUI 的取数逻辑同样只有规则摘要 + 只读本地缓存，不是源码版就能在线看热门/搜索/翻译；区别仅是 2026-12-21 源码版把界面提示改为同时给出 `WorkshopZh.exe top …` 与 `python -m workshop top …`，已发布 exe 仍是旧文案 `python -m workshop top …`，尚未随 Release 发布）。
- **全新解压、两个 key 都不设时，`top` / `search` / `wish` 没有结果**：已发布 exe 三条命令在本次副本/网络环境实测均退出码 2（无候选物品 / 工坊列表页不可匿名访问 / 候选池是空的；其他网络环境可能以其他非零码说明）。真正可用的是单条查询原文：`WorkshopZh.exe show <ID>`（CLI 实测；`show` 不带 `--no-translate` 时也会注明没有翻译 key）与桌面窗口第一行（行为据源码/界面控件与截图核对，本次未启动 GUI 做点击实测）。
- **没有 Steam Web API key 时没有「全量热门」**：`QueryFiles` 免 key 返回 403；`top` / `search` 只能从工坊合集（`--collection`）、指定 ID（`--ids` / `--ids-file`）或本地缓存里找候选，报告会写明覆盖范围；`search` 没 key 时是在候选集里按标题/描述/标签过滤。`wish` 只支持 `--collection` 与本地缓存，不支持 `--ids` / `--ids-file`；召回为空时 `wish.run()` 返回「候选池是空的」，本次实测 CLI 退出码 2（其他网络环境可能以其他非零码说明）。
- **`wish` 的带 key 召回还没实测**：有 key 时走 `QueryFiles.search_text` 逐词查，但发布时本机没有 `STEAM_API_KEY`，demo 走的是本地缓存 / 合集降级路径；没 key 时输出会标「本地缓存/合集（降级，非实时全量）」（完整召回说明在保存的 Markdown 报告里）。
- **DeepSeek key 读取方式（已发布 exe 与源码版不同）**：已发布 v1.0.0 exe 先读环境变量 `DEEPSEEK_API_KEY`，读不到还会兼容读 `~/.dsh/.credentials.yaml` 的 `refs` 段——所以不能把“没设环境变量”等同于“没有 key”。源码版 2026-12-21 起只读环境变量，不再依赖该私有文件（已修，尚未随 Release 发布）。**所有来源都没有可用 key 时**：`show` / 热键小窗只出原文；`wish` 的需求解析退回 `workshop/zh2en.py` 的本地同义词表（**93 条**），只负责拆检索词，不能单独产生候选，表外需求可能拆不出检索词。降级原因写在保存的 Markdown 报告中；命令行屏幕只显示解析来源 `local`，桌面窗口 / 热键小窗 `save=False` 也不打印原因。
- **已发布 v1.0.0 exe 的 `wish` 把非空 Steam key 误当 DeepSeek key（原有缺陷）**：旧 `wish.run()` 只要收到非空 Steam key——环境变量 `STEAM_API_KEY`，或命令行 `wish --key <Steam key>`（旧版 `--key` 优先于环境变量；CLI 把它传给 `wish.run(key=...)`）——就直接把它传给需求解析（无论 `DEEPSEEK_API_KEY` 是否也设置）——Steam key 不是 DeepSeek 凭据，真实调用鉴权失败后被降级为本地同义词表；**仍可继续拆词并经 Steam 召回（若召回有候选仍可能出推荐），但不出 AI 解析结果**。环境变量 `STEAM_API_KEY` 与命令行 `--key` 都不给时，旧 exe 的 DeepSeek 解析才可用（key 取 `DEEPSEEK_API_KEY` 或旧兼容凭据文件）。`show` 的翻译不受此缺陷影响。**源码 2026-12-21 已修**：`wish.run()` 把 Steam key（显式 `key=` 参数或环境变量，二者都走 `steam_key`）只交给 `recall()`，需求解析只取 `translate.find_api_key()`（只读环境变量 `DEEPSEEK_API_KEY`）；已修但尚未随 Release 发布，已发布 exe 未重建仍带此缺陷。
- **`wish` 的条数是目标不是保证**：`-n` 被夹在 3–5，但候选不足或没过闸时可能少于 3 条甚至 0 条（控制台会写「候选池里没有过闸的条目」）；补前置还可能额外插入「（前置）」行。
- **前置关系只认物品页的 `Required items`**：模组描述里口头提到的前置抓不到；物品页 429 等读不到时写「未读到」，不写「无前置」。
- **版本适配只是读数规则，不是可用性保证**：游戏侧读 `api.steamcmd.net` 等通路，取不到就写「未取得 / 未标注」，不猜；时间兜底是相对游戏当前构建的 180 天，游戏时间取不到时只要有更新时间就按适配；无版本标签且订阅量低于 5000 的只进「参考」段（游戏主版本读不到时，有标签也按未标注处理）。
- **数据源现状（见上表）**：`IPublishedFileService/QueryFiles` 免 key 403；工坊列表页匿名 302 到登录墙；工坊物品页 2026-11-22 起默认 Chrome UA 稳定 429，`steam.fetch_item_page` 已内置换 `curl/8.4.0` UA 重试一次；`ISteamApps/UpToDateCheck` 只给整型版本，拿不到语义版本。
- **下载版请勿使用 `hotkey` 与 `autostart on`（唯一例外：曾误运行过时用 `autostart off` 清理）**：两个子命令在 `--help` 里存在，但热键/自启只按源码运行设计。实测 `WorkshopZh.exe autostart status` 给出的写入目标是 `<解压目录>\WorkshopZh\_internal\hotkey-launcher.pyw`，而发行 zip 里没有这个文件；`autostart on` 和**不带 `--no-autostart` 的 `WorkshopZh.exe hotkey`** 都会把 `WorkshopHotkey` 写成这条失效命令。普通双击桌面窗口不写自启项；若曾运行过，用 `WorkshopZh.exe autostart off` 删除。源码版 2026-12-21 已修为默认不写自启、打包运行或默认 launcher 不存在时拒绝写入且不覆盖/删除已有 Run 项（已修，尚未随 Release 发布）。**旧配置提醒**：旧源码版已生成的 `%APPDATA%\WorkshopZh\config.json` 若含 `"autostart": true`，升级后仍会按显式开启处理，下次源码 `hotkey` 仍会写有效自启项；要停止后续重写请把配置改为 `false` 或每次带 `--no-autostart`——它们只阻止以后写入，**不会删除已经存在的有效自启项**，要让已写入的有效 Run 项停止随 Windows 启动，还需另跑一次 `autostart off`（`autostart off` 只删 Run 值、不改配置）。热键/托盘/剪贴板仍只按源码方式使用，实际界面未做自动化实测。
- **下载版的版本信息**：已发布的 v1.0.0 zip 是 2026-11-28 构建的，本次没有重建；2026-12-21 的源码修正（`__version__`、`--version`、DeepSeek key 只读环境变量、`wish` key 路由修复、hotkey 自启保护、GUI 提示文案）都不在已发布 exe 里（实测 `WorkshopZh.exe --version` 不支持）。

## 文件清单

| 文件 | 作用 |
|---|---|
| `workshop/cli.py` | 命令行入口：`top` / `show` / `search` / `gui` / `wish` / `hotkey` / `autostart` / `cache` 子命令与输出，顶层 `--version` |
| `workshop/steam.py` | 官方接口调用、批量分批、合集展开、列表页可用性探测 |
| `workshop/parse.py` | 物品页 HTML → 结构化字段（前置 / DLC / 不兼容 / 截图数） |
| `workshop/summarize.py` | 三行摘要 + 四档判定（纯规则） |
| `workshop/report.py` | Markdown / HTML 两个渲染器 |
| `workshop/wish.py` | `wish` 流水线：解析 → 召回 → 适配闸 → 报告；CLI 与 GUI 共用 `run()` |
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
