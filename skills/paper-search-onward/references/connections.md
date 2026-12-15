# 科研工具配置与连接检查

只检查本次要用的能力。用户要求指导配置时，一次处理一个入口，给出当前动作和成功标志。先查已有设置，避免重复安装。持久设置变更前说明文件或开关、用途和影响范围，完成后说明实际改动。账号登录由用户在官方界面完成，密钥和登录信息留在授权界面。

## 判断连接是否可用

区分“配置已存在”“身份已登录”和“目标功能能返回数据”。例如搜索失效时，按编号读到论文只证明单篇读取可用。用公开样本验证，说明哪些已测、部分可用或尚未验证。对瞬时失败的只读查询重试一次，遵守服务端等待时间。仍受限时按下表选替代来源，保留用户限定的范围。

## 项目内的两个 MCP

在项目根目录查看 项目配置 `.codex/config.toml`（如有）。换机器时保留服务名和各自的查询工具白名单，核对本机路径。用下面的命令检查 Codex 是否识别配置。若配置未加载，先确认打开的是本项目及其信任状态，必要时在项目中重新打开会话。[Codex MCP 说明](https://developers.openai.com/codex/mcp/)

```powershell
codex mcp get openalex
codex mcp get zotero-local
```

| 服务 | 首次连接或恢复 | 实测与替代 |
| --- | --- | --- |
| [OpenAlex](https://help.openalex.org/access/connector/) | 使用 `[mcp_servers.openalex]` 的官方地址 `https://mcp.openalex.org/mcp` 和 `openalex:query` 权限。缺少授权时在项目目录运行 `codex mcp login openalex --scopes openalex:query`，在浏览器完成授权 | 用 `get_work` 查询 `W3098425262` 核对 RAG 论文。需要搜索时再测 `search_works`，追引用 `list_citations`，核验书目用 `resolve_references`。限流时可用内置学术搜索、公开脚本或论文集 |
| [Zotero 本地 API](https://www.zotero.org/support/dev/web_api/v3/local_api) | 启动桌面端，检查“编辑 → 设置 → 高级 → 允许此计算机上的其他应用程序与 Zotero 通讯”。此开关持续生效，允许其他本机应用读取文库。`[mcp_servers.zotero-local]` 的 `command` 指向 Python 解释器，`cwd` 指向本技能的 `scripts` 目录，入口为 [zotero_mcp.py](../scripts/zotero_mcp.py) | `library_status` 返回 `ok=true` 说明本地 API 可达。`offline` 先检查桌面端，`disabled` 检查开关。MCP 未加载时可用[本地只读脚本](library-export.md)。无需提供 Zotero 云端密钥 |

## Codex 插件与公开接口

优先查当前工具列表，用服务名和操作名定位，避免保存带随机标识的工具前缀。缺少插件时在 Codex 的插件管理中按服务名查找并连接，授权失效时在对应插件详情重新连接。

| 入口 | 最小验证 | 失效时的选择 |
| --- | --- | --- |
| Hugging Face 论文 | 身份用 `hf_whoami` 检查。用 `hf_papers_search` 搜 `retrieval augmented generation`，用 `hf_paper_read` 读 `2005.11401`。看 `source` 是否为 `full_text` 或 `abstract_only`，按 `nextOffset` 继续读取，单次片段不代表通读 | 旧 `paper_search` 等若报 `not returned by tools/list`，先查新版 `hf_*` 工具。公开论文可改查 [Papers](https://huggingface.co/papers) 或 arXiv |
| Hugging Face 复现资源 | 用 `hf_models_search` 搜 `bert-base-uncased`、`hf_datasets_search` 搜 `squad`、`hf_spaces_search` 搜 `document question answering`。已知仓库名可用 `hf_repo_info` | 按需查[模型](https://huggingface.co/models)、[数据集](https://huggingface.co/datasets)和 [Spaces](https://huggingface.co/spaces) 的公开页面 |
| [Consensus](https://docs.consensus.app/mcp-plans-and-access) | 用 `search` 查一个具体问题，按返回标识用 `fetch` 读摘要。只测连接时避免重复消耗搜索额度 | 基础检索优先使用免费功能。额度用尽可改用 OpenAlex，全文查开放版本，引用关系查论文原文 |
| [GitHub](https://github.com/) | `search_repositories` 查论文或项目名，`fetch_file` 读公开 README 或实现文件。对照论文中作者给出的仓库链接 | 公开仓库、作者项目页和版本文档。读取公开代码无需索取私人仓库授权 |
| 内置搜索、[arXiv](https://info.arxiv.org/help/api/user-manual.html)、[Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) | 无需额外登录。内置学术搜索找预印本，网页搜索核对原始发布页。联合查询用[公开检索脚本](library-export.md#公开检索与导出) | 分别核查返回条目和报错。单个来源失败时保留其他有效结果，未查到 DOI 可按题名查会刊官网 |

## 需要网页时

- **[Google Scholar Labs](https://scholar.google.com/scholar_labs/search)** 在 Edge 登录后用研究问题提问。回到[谷歌学术](https://scholar.google.com/)查看被引、其他版本和学校图书馆链接。按网页允许的方式补查，遇到验证就改用可访问来源或由用户完成验证。
- **[ResearchRabbit](https://app.researchrabbit.ai/)** 从公开题名或 DOI 开始找相似论文。若用户要求关联 Zotero，使用 Library 中的 Zotero 入口完成网页授权。能列出分类仅说明已关联。导入只选用户指定的文献，留意[免费导入和付费同步的区别](https://learn.researchrabbit.ai/en/articles/12796541-how-to-import-papers-from-zotero-into-researchrabbit-import-vs-sync)。本机只读 MCP 独立工作。
- **[Zotero Connector](https://www.zotero.org/download/)** 在 Edge 检查扩展是否启用。需要收藏时用论文页工具栏图标保存，并在桌面端核对条目及附件。仅检查连接时无需创建测试条目。
- **中文与订阅论文** 经学校图书馆核实知网、万方、IEEE、ACM 等权限。没有权限时优先找作者公开稿。DBLP 网页可补查计算机会议，Semantic Scholar 可补查引文。付费墙、限流或人机验证导致的缺口需据实标注。

费用问题通过服务商官方页面核对当期规则。区分平台标准、账号实测与本次额外支出。
