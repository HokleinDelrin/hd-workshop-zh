"""工坊描述整篇翻译：DeepSeek Chat Completions + 分块 + 落盘缓存。

为什么要这一层
- 用户要的是「原文全文的中文」，不是「四档结论」：主输出必须是逐段翻译，结论只留末尾一小段。
- 翻译不许编：原文没有的句子不许出现在中文里。做法是**按块对位**——每块带编号发给模型，
  回来按编号回填；编号对不上就重试一次，还不行就把那块标成「（这块没译出来）」，
  绝不拿一句猜的顶上去。

三条硬约束（改之前先看 tests/test_translate.py）
1. 每次请求 ≤ CHUNK_LIMIT 字符；超长的单段先在句号/问号处切开当「续段」，拼回去时再合回来。
2. 同一个 (模型, 提示词版本, 原文) 只烧一次 token，落盘 out/translate-cache/。
3. 中文本来就够多（汉字数 > 拉丁字母数）就不调模型，直接原样返回。

只依赖标准库（urllib 走 net.py），不新增第三方包。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from pathlib import Path

from . import net

DEFAULT_MODEL = "deepseek-chat"
ENDPOINT = "https://api.deepseek.com/v1/chat/completions"
CHUNK_LIMIT = 2000            # 单次请求的原文上限（字符）
PROMPT_VERSION = "v1"         # 改提示词就改这个，缓存自然失效
CACHE_DIR = Path("out") / "translate-cache"
KEY_ENV = "DEEPSEEK_API_KEY"
CREDENTIALS = Path.home() / ".dsh" / ".credentials.yaml"

CJK = re.compile(r"[\u4e00-\u9fff]")
LATIN = re.compile(r"[A-Za-z]")
MARK = re.compile(r"^\s*@@\s*(\d+)\s*@@\s*$", re.M)
FENCE = re.compile(r"^\s*```[\w-]*\s*$")

PROMPT = """你是 Steam 创意工坊模组描述的中文译者。把下面带编号的英文段落逐段翻成简体中文。

硬规则（违反即算错）：
1. 只译不加。原文没有的信息一个字都不要补；不要添加「这款模组」「此外」「总的来说」这类原文没有的过渡句。
2. 每段以完全相同的编号标记行开头（例如 @@3@@），一段一个标记；不要合并段落、不要拆段、不要改编号、不要漏段。
3. 段内的换行与列表符号（-、*、1.）照原样保留，不要把它们合并成一行。
4. 游戏内术语、模组名、Build 版本号（B41/B42）、键位、文件名、代码标识符保留英文；
   首次出现时在括号里给中文解释，例如 Sorting（物品排序）。
5. 已经是中文、或只有数字和符号的段落，原样返回。
6. 只输出标记行与译文，不要输出解释、标题、总结或 ``` 代码块围栏。

待译段落：
"""


class TranslateError(RuntimeError):
    """翻译层失败。消息直接给用户看，禁止包含英文堆栈。"""


# ---------------------------------------------------------------- 取 key

def find_api_key(env_var: str = KEY_ENV, creds: Path | None = None) -> str:
    """环境变量优先，其次 ~/.dsh/.credentials.yaml 的 refs 段。找不到返回空串。"""
    key = (os.environ.get(env_var) or "").strip()
    if key:
        return key
    path = Path(creds) if creds else CREDENTIALS
    try:
        text = path.read_text("utf-8", "replace")
    except OSError:
        return ""
    # 只认 refs: 段里的 KEY: sk-xxx，避免把别的服务凭证当成翻译 key
    m = re.search(rf"(?m)^\s*{re.escape(env_var)}\s*:\s*(\S+)\s*$", text)
    return m.group(1).strip() if m else ""


# ---------------------------------------------------------------- 分段

def split_blocks(text: str) -> list:
    """切段。空行一定断段；单换行只在「上一行没写完」或「是列表/连续链接」时才接上。

    Steam 的描述是被 <br> 切出来的，一段内部往往没有空行，但也有真正折行的长句；
    这条规则同时照顾两种写法：折行接回去，句末标点之后的单换行断段。
    """
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    blocks, buf = [], []
    for raw in text.split("\n"):
        line = raw.rstrip()
        if not line.strip():
            if buf:
                blocks.append("\n".join(buf))
                buf = []
            continue
        if buf and _joins(buf[-1], line):
            buf.append(line)
        else:
            if buf:
                blocks.append("\n".join(buf))
            buf = [line]
    if buf:
        blocks.append("\n".join(buf))
    return [b for b in (blk.strip("\n") for blk in blocks) if b.strip()]


URL_ONLY = re.compile(r"^(?:https?://\S+\s*)+$")
LIST_MARK = re.compile(r"^\s*(?:[-*•+]|\d+[.)])\s+")
END_PUNCT = re.compile(r"""[.!?:;。！？：；…)"'”’）】」』\]】]$""")


def _joins(prev: str, line: str) -> bool:
    """这一行算不算上一段的续行：连续链接、列表项、或上一行没写完。

    链接行单独成段（连续链接归一段）：图片/链接要么原样保留，要么整段翻，混进正文只会
    把「译文里夹一串 imgur」变成常态。
    """
    prev, line = prev.strip(), line.strip()
    if URL_ONLY.match(prev) or URL_ONLY.match(line):
        return bool(URL_ONLY.match(prev) and URL_ONLY.match(line))
    if LIST_MARK.match(line):
        return True
    return not END_PUNCT.search(prev)


def is_verbatim(block: str) -> bool:
    """纯链接/分隔图/符号的块不送模型，原样保留（省 token，也不会被改坏）。"""
    lines = [ln.strip() for ln in (block or "").split("\n") if ln.strip()]
    if not lines:
        return True
    if all(URL_ONLY.match(ln) for ln in lines):
        return True
    return not (LATIN.search(block) or CJK.search(block))


def _needs_translation(text: str) -> bool:
    """汉字已经比拉丁字母多，就当它本来就是中文，不烧 token。"""
    return len(LATIN.findall(text)) > len(CJK.findall(text))


_SENT_SPLIT = re.compile(r"(?<=[.!?;:])\s+")


def _split_oversized(block: str, limit: int) -> list:
    """单段超过 limit 时按句子切开，尽量贴着 limit。切不开就硬切，保证不超限。"""
    if len(block) <= limit:
        return [block]
    pieces = []
    buf = ""
    for sent in _SENT_SPLIT.split(block):
        while len(sent) > limit:            # 单句就超限：硬切
            if buf:
                pieces.append(buf)
                buf = ""
            pieces.append(sent[:limit])
            sent = sent[limit:]
        if not buf:
            buf = sent
        elif len(buf) + 1 + len(sent) <= limit:
            buf = buf + " " + sent
        else:
            pieces.append(buf)
            buf = sent
    if buf:
        pieces.append(buf)
    return [p for p in pieces if p]


def build_units(blocks, limit: int = CHUNK_LIMIT, indices=None) -> list:
    """把段落摊平成 [(块号, 块内第几片, 文本)]，每片都 ≤ limit。块号默认就是下标。"""
    indices = list(indices) if indices is not None else list(range(len(blocks)))
    units = []
    for bi, block in zip(indices, blocks):
        for pi, piece in enumerate(_split_oversized(block, limit)):
            units.append((bi, pi, piece))
    return units


def pack_units(units, limit: int = CHUNK_LIMIT) -> list:
    """把单元按顺序装进若干批，每批原文合计 ≤ limit，段落顺序不变。"""
    chunks, cur, size = [], [], 0
    for idx, (_bi, _pi, text) in enumerate(units):
        add = len(text) + (1 if cur else 0)
        if cur and size + add > limit:
            chunks.append(cur)
            cur, size = [], 0
            add = len(text)
        cur.append(idx)
        size += add
    if cur:
        chunks.append(cur)
    return chunks


def assemble(units, translated: dict, all_blocks=None, verbatim=()) -> list:
    """把译好的单元按原文块号拼回段落。缺片的块标出来，不拿猜的补。

    同一块被切成多片时（超长段），片与片之间用空格接回——切分点本来就是空白。
    all_blocks + verbatim 用来把「不送模型的纯链接段」原位插回去。
    """
    verbatim = set(verbatim or ())
    by_block: dict = {}
    for idx, (bi, pi, src) in enumerate(units):
        by_block.setdefault(bi, []).append((pi, src, translated.get(idx)))
    blocks, missing = [], 0
    order = range(len(all_blocks)) if all_blocks is not None else sorted(by_block)
    for bi in order:
        if all_blocks is not None and bi in verbatim:
            blocks.append({"src": all_blocks[bi], "zh": all_blocks[bi]})
            continue
        pieces = sorted(by_block.get(bi, []))
        if not pieces:
            continue
        src = " ".join(src for _pi, src, _zh in pieces)
        parts = [zh for _pi, _src, zh in pieces if zh]
        lost = any(zh is None for _pi, _src, zh in pieces)
        zh = " ".join(parts)
        if lost:
            missing += 1
            zh = (zh + "\n（这段有一句没译出来，见原文）") if zh else "（这段没译出来，见原文）"
        blocks.append({"src": src, "zh": zh})
    return blocks, missing


# ---------------------------------------------------------------- 调模型

def _chat(payload: dict, key: str) -> str:
    """默认传输层：POST DeepSeek Chat Completions，返回 choices[0].message.content。"""
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    try:
        _url, _status, text = net.fetch(ENDPOINT, body, headers, timeout=120.0,
                                        retries=3, what="DeepSeek 翻译")
    except net.NetError as exc:
        raise TranslateError(f"翻译接口不可达：{exc}") from exc
    try:
        data = json.loads(text)
    except ValueError:
        raise TranslateError(f"翻译接口返回的不是 JSON：{text[:120]}") from None
    if isinstance(data, dict) and data.get("error"):
        msg = data["error"].get("message") if isinstance(data["error"], dict) else data["error"]
        hint = "（检查 DEEPSEEK_API_KEY 是否有效）" if "auth" in str(msg).lower() else ""
        raise TranslateError(f"翻译接口报错：{msg}{hint}")
    try:
        return data["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError):
        raise TranslateError(f"翻译接口返回结构不对：{text[:120]}") from None


def _strip_fence(text: str) -> str:
    lines = [ln for ln in (text or "").split("\n") if not FENCE.match(ln)]
    return "\n".join(lines).strip()


def parse_marked(text: str) -> dict:
    """解析 @@n@@ 标记 → {块号: 译文}。没标记返回空 dict。"""
    out, cur, buf = {}, None, []
    for line in _strip_fence(text).split("\n"):
        m = MARK.match(line)
        if m:
            if cur is not None:
                out[cur] = "\n".join(buf).strip()
            cur, buf = int(m.group(1)), []
        elif cur is not None:
            buf.append(line)
    if cur is not None:
        out[cur] = "\n".join(buf).strip()
    return {k: v for k, v in out.items() if v}


def _prompt_for(pieces) -> str:
    """pieces: [(块号, 文本)]，编号从 1 起，回填时再映射回块号。"""
    body = "\n\n".join(f"@@{n}@@\n{text}" for n, (_bi, text) in enumerate(pieces, 1))
    return PROMPT + body


# ---------------------------------------------------------------- 缓存

def cache_path(pid, digest: str, cache_dir: Path | None = None) -> Path:
    root = Path(cache_dir) if cache_dir else CACHE_DIR
    name = f"{pid or 'item'}-{digest[:16]}.json"
    return root / name


def _digest(model: str, text: str) -> str:
    raw = f"{PROMPT_VERSION}\x00{model}\x00{text}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _load_cache(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("blocks") else None


def _save_cache(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=1), "utf-8")
    os.replace(tmp, path)


# ---------------------------------------------------------------- 对外主函数

def translate(pid, desc, *, model: str = DEFAULT_MODEL, key: str = "",
              cache_dir: Path | None = None, transport=None, log=None) -> dict:
    """把整篇描述翻成中文，逐段对应。

    返回 {"blocks": [{"src", "zh"}...], "cached": bool, "calls": int,
          "model": str, "skipped": str, "cache_file": str, "missing": int}
    """
    text = (desc or "").strip()
    blocks = split_blocks(text)
    result = {"blocks": [{"src": b, "zh": b} for b in blocks], "cached": False, "calls": 0,
              "model": model, "skipped": "", "cache_file": "", "missing": 0}
    if not blocks:
        result["skipped"] = "empty"
        return result
    if not _needs_translation(text):
        result["skipped"] = "already-zh"
        return result

    verbatim = [i for i, b in enumerate(blocks) if is_verbatim(b)]
    translatable = [(i, b) for i, b in enumerate(blocks) if i not in set(verbatim)]
    if not translatable:
        result["skipped"] = "no-text"
        return result

    digest = _digest(model, "\n\x01\n".join(blocks))
    path = cache_path(pid, digest, cache_dir)
    result["cache_file"] = str(path)
    hit = _load_cache(path)
    if hit:
        result.update({"blocks": hit["blocks"], "cached": True, "model": hit.get("model", model)})
        if log:
            log(f"  翻译命中缓存：{path}")
        return result

    key = key or find_api_key()
    if not key:
        raise TranslateError(
            "没有翻译用的 key：设环境变量 DEEPSEEK_API_KEY，"
            f"或把它写进 {CREDENTIALS} 的 refs 段。")
    transport = transport or _chat

    units = build_units([b for _i, b in translatable], indices=[i for i, _b in translatable])
    chunks = pack_units(units)
    if log:
        log(f"  翻译 {len(blocks)} 段（其中 {len(verbatim)} 段纯链接，不送模型）/ {len(text)} 字，"
            f"分 {len(chunks)} 批（每批 ≤{CHUNK_LIMIT} 字）")

    translated: dict = {}
    calls = 0
    for ci, chunk in enumerate(chunks, 1):
        pieces = [(units[i][0], units[i][2]) for i in chunk]
        payload = {"model": model, "temperature": 0.2, "stream": False,
                   "messages": [{"role": "user", "content": _prompt_for(pieces)}]}
        raw = transport(payload, key)
        calls += 1
        got = parse_marked(raw)
        if not got and len(pieces) == 1:            # 单段没带标记：整段当译文，仍算对位
            body = _strip_fence(raw).strip()
            if body:
                got = {1: body}
        for n, (bi, _src) in enumerate(pieces, 1):
            if got.get(n):
                translated[chunk[n - 1]] = got[n]
        lost = [i for i in chunk if i not in translated]
        if lost and log:
            log(f"  第 {ci}/{len(chunks)} 批有 {len(lost)} 段没对上编号，重试")
        if lost:                                    # 只重试漏掉的那几段，不整批重发
            retry_pieces = [(units[i][0], units[i][2]) for i in lost]
            payload2 = {"model": model, "temperature": 0.2, "stream": False,
                        "messages": [{"role": "user", "content": _prompt_for(retry_pieces)}]}
            raw2 = transport(payload2, key)
            calls += 1
            got2 = parse_marked(raw2)
            if not got2 and len(retry_pieces) == 1:
                body = _strip_fence(raw2).strip()
                if body:
                    got2 = {1: body}
            for n, idx in enumerate(lost, 1):
                if got2.get(n):
                    translated[idx] = got2[n]

    pairs, missing = assemble(units, translated, all_blocks=blocks, verbatim=verbatim)
    result.update({"blocks": pairs, "calls": calls, "missing": missing})
    if missing and log:
        log(f"  有 {missing} 段没译出来（已标在输出里，没有拿猜测补）")
    _save_cache(path, {"id": str(pid or ""), "model": model, "prompt_version": PROMPT_VERSION,
                       "saved_at": int(time.time()), "source_len": len(text),
                       "blocks": pairs})
    return result


# ---------------------------------------------------------------- 渲染

def render_console(blocks, *, show_raw: bool = False) -> str:
    """终端里的主输出：一段一段的中文；show_raw 时把原文并排放在上面。"""
    if not blocks:
        return "（没有描述，只有标题）"
    out = []
    for n, pair in enumerate(blocks, 1):
        if show_raw:
            out.append(f"[{n}] 原文：{pair['src']}")
            out.append(f"[{n}] 中文：{pair['zh']}")
        else:
            out.append(f"[{n}] {pair['zh']}")
        out.append("")
    return "\n".join(out).rstrip()


def render_markdown(pid, title, blocks, *, meta=None, verdict_lines=None,
                    source_url: str = "", generated_at: str = "") -> str:
    """`## 原文` 段落 + `## 中文` 对应段落，最后（可选）≤3 行结论。"""
    meta = meta or {}
    lines = [f"# {title or '(无标题)'}", ""]
    lines.append(f"- 工坊 ID：{pid}")
    if source_url:
        lines.append(f"- 原页：{source_url}")
    for key in ("订阅", "最后更新", "标签", "作者", "翻译", "缓存"):
        if meta.get(key):
            lines.append(f"- {key}：{meta[key]}")
    if generated_at:
        lines.append(f"- 生成时间：{generated_at}")
    lines += ["", "## 原文", ""]
    if not blocks:
        lines.append("（没有描述，只有标题）")
    for n, pair in enumerate(blocks, 1):
        lines += [f"**[{n}]**", "", pair["src"], ""]
    lines += ["## 中文", ""]
    if not blocks:
        lines.append("（没有描述，只有标题）")
    for n, pair in enumerate(blocks, 1):
        lines += [f"**[{n}]**", "", pair["zh"], ""]
    if verdict_lines:
        lines += ["## 结论", ""]
        lines += list(verdict_lines)[:3]
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
