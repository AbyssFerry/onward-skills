"""Read-only Zotero Local API v3 client for the personal library."""
import http.client
import json
import re
from functools import cache, wraps
from urllib.parse import quote, urlencode


_MAX_BYTES = 16 * 1024 * 1024
_EXCLUDE = ("note", "annotation", "attachment")


class _Error(Exception):
    pass


def _api(fn):
    @wraps(fn)
    def call(*args, **kwargs):
        try:
            return {"ok": True, **fn(*args, **kwargs)}
        except _Error as exc:
            code, message = exc.args
        except TimeoutError:
            code, message = "timeout", "Zotero 本地请求超时。"
        except (OSError, http.client.HTTPException):
            code, message = "offline", "无法连接本机 Zotero，请确认客户端已启动。"
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            code, message = "invalid_response", "Zotero 本地 API 返回格式异常。"
        return {"ok": False, "code": code, "error": message}
    return call


def _key(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Z0-9]{8}", value):
        raise _Error("invalid_key", "Zotero 键须为 8 位大写英文字母或数字。")
    return value


def _number(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise _Error("invalid_input", f"{name} 须为 {low} 到 {high} 之间的整数。")


def _get(path="", **params):
    url = "/api/users/0/" + path if path else "/api/"
    if path == "itemTypes":
        url = "/api/itemTypes"
    if params:
        url += "?" + urlencode(params, doseq=True, quote_via=quote)
    conn = http.client.HTTPConnection("127.0.0.1", 23119, timeout=5)
    try:
        conn.request("GET", url, headers={"Zotero-API-Version": "3"})
        res = conn.getresponse()
        if res.status == 403:
            raise _Error("disabled", "请在 Zotero 设置的高级页面启用本机应用通信。")
        if res.status == 404:
            raise _Error("not_found", "资源不存在，或附件尚无全文索引。")
        if res.status != 200:
            raise _Error("http_error", f"Zotero 返回 HTTP {res.status}，未跟随重定向。")
        if not path:
            return {"apiVersion": res.getheader("Zotero-API-Version")}
        raw = res.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            raise _Error("too_large", "Zotero 响应超过 16 MiB。")
        count = res.getheader("Total-Results")
        data = raw.decode().split() if params.get("format") == "keys" else json.loads(raw)
        return data, int(count) if count is not None else None
    finally:
        conn.close()


@_api
def status():
    return _get()


@cache
def _paper_types():
    # Zotero 9 re-scopes the search for each itemType parameter. Stacking
    # negatives can lose the collection/query scope and reintroduce children.
    types, _ = _get("itemTypes")
    regular = [t["itemType"] for t in types if t["itemType"] not in _EXCLUDE]
    if not regular or not all(re.fullmatch("[a-zA-Z]+", s) for s in regular):
        raise _Error("invalid_response", "无法确认 Zotero 文献类型。")
    return " || ".join(regular)


def _page(path, start, limit, **params):
    _number(start, 0, 1_000_000, "start")
    _number(limit, 1, 50, "limit")
    rows, total = _get(path, start=start, limit=limit, **params)
    if not isinstance(rows, list) or len(rows) > limit:
        raise _Error("invalid_response", "Zotero 分页响应异常。")
    end = start + len(rows)
    more = end < total if total is not None else len(rows) == limit
    return rows, dict(start=start, limit=limit, total=total,
                      nextStart=end if more and rows else None)


@_api
def collections(start=0, limit=25):
    rows, page = _page("collections", start, limit)
    page["collections"] = [
        dict(key=row["key"], name=row["data"]["name"],
             parentCollection=row["data"].get("parentCollection", False))
        for row in rows]
    return page


def _paper(row):
    data = row["data"]
    fields = ("itemType", "title", "creators", "date", "publicationTitle",
              "proceedingsTitle", "DOI", "url", "volume", "issue", "pages")
    return {"key": row["key"], **{k: data[k] for k in fields if k in data}}


@_api
def search(query="", collection="", start=0, limit=10):
    if not isinstance(query, str) or len(query) > 500:
        raise _Error("invalid_input", "query 须为最多 500 字的字符串。")
    prefix = "" if collection == "" else f"collections/{_key(collection)}/"
    params = {"q": query.strip(), "qmode": "titleCreatorYear"} if query.strip() else {}
    rows, page = _page(prefix + "items/top", start, limit, itemType=_paper_types(), **params)
    if any(row["data"]["itemType"] in _EXCLUDE for row in rows):
        raise _Error("invalid_response", "Zotero 返回了不属于文献的条目，未采用该页结果。")
    page["items"] = [_paper(row) for row in rows]
    return page


@_api
def item(key):
    # Zotero 9 can ignore itemKey when combined with itemType. Check membership
    # using keys alone, then retrieve just the requested bibliographic record.
    _key(key)
    valid, _ = _get("items/top", format="keys", itemType=_paper_types())
    if key not in valid:
        raise _Error("not_found", "未找到对应的顶层文献。")
    rows, _ = _page("items/top", 0, 1, itemKey=key)
    if not rows or rows[0]["key"] != key or rows[0]["data"]["itemType"] in _EXCLUDE:
        raise _Error("not_found", "未找到对应的顶层文献。")
    keys, page = _page(f"items/{key}/children", 0, 50, itemType="attachment", format="keys")
    return dict(**_paper(rows[0]), abstractNote=rows[0]["data"].get("abstractNote", ""),
                attachmentKeys=[_key(k) for k in keys], attachmentCount=page["total"],
                attachmentsTruncated=page["nextStart"] is not None)


@_api
def fulltext(key, offset=0, length=4000):
    _number(offset, 0, _MAX_BYTES, "offset")
    _number(length, 1, 12000, "length")
    data, _ = _get(f"items/{_key(key)}/fulltext")
    text = data["content"]
    if not isinstance(text, str) or not text:
        raise _Error("not_found", "附件尚无可读全文索引。")
    end = offset + length
    fields = ("indexedPages", "totalPages", "indexedChars", "totalChars")
    return dict(key=key, offset=offset, content=text[offset:end], contentLength=len(text),
                nextOffset=end if end < len(text) else None,
                **{k: data[k] for k in fields if k in data})
