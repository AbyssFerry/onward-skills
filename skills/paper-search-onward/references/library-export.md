# 本地文库与 RIS

## 只读查询 Zotero

随附的 `zotero-local` 只查本机个人文库。只取本次任务所需的条目，所查内容会进入当前会话。个人笔记、附件、未公开选题和私人分类名留在任务范围内。用户要求外部核验且允许联网时，使用可公开的 DOI 或题名。

| 需要什么 | 操作 | 结果判断 |
| --- | --- | --- |
| 确认可访问 | `library_status` | 接口离线或未启用时查看[连接检查](connections.md#项目内的两个-mcp)。仅查库的任务保持在本机 |
| 指定分类 | `list_collections` 查名称、`key` 和 `parentCollection` | 同名时按父级路径区分，无法判断时请用户指定。若要求包含子分类，按父子关系逐个查，按条目键去重 |
| 找文献 | `search_items` 可组合 `collection` 分类键与 `query`。从 `start=0` 开始，按 `nextStart` 翻页 | `query` 检索题名、作者和年份。要按摘要或正文筛选需再读候选条目。分页也适用于分类查询 |
| 读摘要与附件 | `get_item(key=文献键)` 查 `abstractNote` 和 `attachmentKeys` | 区分文献键与附件键。`attachmentsTruncated` 为真时附件列表不完整 |
| 查论文论据 | `read_fulltext(key=附件键, offset=0)`，按返回的 `nextOffset` 继续 | 偏移量按字符计。核对 `indexedPages` 和 `totalPages` 等覆盖信息。索引缺失时说明可读范围。需要准确页码或表格时核对可访问的 PDF |

若用户要求底层查询也严格限于某分类，注意 `get_item` 会在本机核对全库顶层文献键。此时将 `search_items` 限定到指定分类，只用返回的题录，或使用用户提供的该分类导出文件。

若会话未加载 MCP，可从技能根目录（SKILL.md 所在目录）用[相同的只读实现](../scripts/zotero_local.py)检查状态。其余操作依次对应 `collections`、`search`、`item`、`fulltext`，参数与上表一致。

```powershell
python -E -B -S -X utf8 -c "import sys; sys.path.insert(0,'scripts'); import zotero_local as z; print(z.status())"
```

## 公开检索与导出

在技能根目录（SKILL.md 所在目录）执行[联合检索脚本](../scripts/search.py)。只发送适合公开的检索式。Crossref 查期刊和会议，arXiv 查预印本。示例年份与关键词可替换。

```powershell
python -X utf8 scripts/search.py "retrieval augmented generation" --since 2024 --limit 5
```

- `--since` 是起始年份。`--limit` 是每个来源的上限，范围 1 至 50。看 JSON 的 `errors` 与 `records`，退出码为零时也可能只有一个来源成功。需要严格日期区间时逐篇核对日期。
- **全部初筛候选**可在命令末尾加 `--ris "候选文献.ris"`，使用项目内未占用的绝对路径。脚本按 DOI 或 URL 初步去重。另查同题不同版本，核验 arXiv 记录的 `related_doi` 后再引用正式版。
- **只导出入选论文**时先筛选和核对题录，再用 `search.py` 的 `ris_record(paper)` 逐条写出选定的 `records`。另有来源时先把记录整理为同样的 `source, title, authors, year, venue, doi, url, ris_type` 字段。保留已确认的正式版或用户指定版本。用 UTF-8 独占新建文件，核对 `TY`、`ER` 数量和题名与入选清单一致。
- 返回实际生成文件的链接和条数。RIS 可通过 Zotero 的“文件 → 导入 → 文件”导入。脚本不会修改文献库。
