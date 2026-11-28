"""HTTP 层：只用标准库 urllib，带重试上限与中文错误提示。

约定
- 对外失败一律抛 NetError，消息里写明「重试了几次 + 最后原因」，不静默吞掉。
- 代理走环境变量 HTTP_PROXY / HTTPS_PROXY（urllib 默认行为），不自己造轮子。
- 网络失败不无限重试：MAX_RETRIES 次后直接报错，调用方决定是否降级。
"""
from __future__ import annotations

import json
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)
DEFAULT_TIMEOUT = 25.0
MAX_RETRIES = 3           # 含首次，共 3 次
BACKOFF = (1.0, 3.0)      # 两次重试之间等待秒数
NO_RETRY_STATUS = {400, 401, 403, 404, 405, 410}


class NetError(RuntimeError):
    """网络层失败。消息直接给用户看，禁止包含英文堆栈。"""


def _decode(raw: bytes, headers) -> str:
    ctype = ""
    try:
        ctype = headers.get("Content-Type") or ""
    except Exception:                                    # headers 可能是 None
        ctype = ""
    candidates = []
    m = re.search(r"charset=([\w\-]+)", ctype, re.I)
    if m:
        candidates.append(m.group(1))
    candidates += ["utf-8", "gb18030", "latin-1"]
    for enc in candidates:
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", "replace")


def fetch(url, data=None, headers=None, timeout=DEFAULT_TIMEOUT, retries=MAX_RETRIES,
          what="", log=None):
    """发一次请求，最多重试 retries 次。返回 (最终URL, 状态码, 文本)。"""
    hdrs = {"User-Agent": DEFAULT_UA, "Accept-Language": "en-US,en;q=0.9"}
    if headers:
        hdrs.update(headers)

    last = ""
    attempts = max(1, int(retries))
    for attempt in range(1, attempts + 1):
        req = urllib.request.Request(url, data=data, headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.geturl(), resp.status, _decode(resp.read(), resp.headers)
        except urllib.error.HTTPError as exc:
            last = f"HTTP {exc.code} {exc.reason}"
            if exc.code in NO_RETRY_STATUS:
                break
        except (urllib.error.URLError, ssl.SSLError, TimeoutError, ConnectionError, OSError) as exc:
            last = f"{type(exc).__name__}: {exc}"
        if log:
            log(f"  [重试 {attempt}/{attempts}] {what or url} —— {last}")
        if attempt < attempts:
            time.sleep(BACKOFF[min(attempt - 1, len(BACKOFF) - 1)])

    raise NetError(f"{what or url} 请求失败（已试 {attempts} 次）：{last}")


def get_text(url, headers=None, timeout=DEFAULT_TIMEOUT, retries=MAX_RETRIES, what="", log=None):
    _, _, text = fetch(url, None, headers, timeout, retries, what, log)
    return text


def get_json(url, headers=None, **kw):
    _, _, text = fetch(url, None, headers, **kw)
    try:
        return json.loads(text)
    except ValueError as exc:
        raise NetError(f"返回的不是 JSON（{str(exc)[:60]}）") from exc


def post_form_json(url, fields, **kw):
    body = urllib.parse.urlencode(fields).encode("utf-8")
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    _, _, text = fetch(url, body, headers, **kw)
    try:
        return json.loads(text)
    except ValueError as exc:
        raise NetError(f"返回的不是 JSON（{str(exc)[:60]}）") from exc
