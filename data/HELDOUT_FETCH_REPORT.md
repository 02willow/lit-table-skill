# HELDOUT_FETCH_REPORT — held-out 论文全文抓取（round 1，rsi/v1 前置）

- 执行：Nova，2026-11-26（UTC+8），Venus `[machine ID omitted]`
- 未调用 DeepSeek，API 花费 0 CNY；未读取 `eval/gold/`；未修改 `skill/` 与 `harness/`
- 脚本：`harness/fetch_papers.py`（sha256 `4bfc3ea3…f8f2`）+ `harness/common.py`（`fe916a01…1fae`），与仓库一致；在 Venus 上我自己的会话目录里另建了独立副本（复制 harness、`eval/tasks/{dev,heldout}`、dev 的 MANIFEST，**不含 gold**），用 Cole 的 venv（PyMuPDF 1.24.11），未改动 Cole 的目录
- 命令：`fetch_papers.py --split heldout --jobs 1`（单连接；脚本自带 API 查询后、PDF 下载后各 3 s 间隔）
- 状态：**115/116 成功，1 篇失败（撤稿，arXiv 不提供最新版 PDF）**。脚本退出码为 1，原因是这篇失败
- 抓取过程没有接入实验看板（exp_sdk）。本任务只做数据准备，不产生实验指标，日志是唯一记录

## 1. 时间线（Venus 系统时钟，CST）
| 轮次 | 开始 | 结束 | 时长 | 结果 |
|---|---|---|---|---|
| 首轮（116 篇） | 00:07:32 | 02:39:44 | 2 h 32 min | 114 ok，2 FAIL |
| 重试（脚本自动跳过已完成） | 02:43:36 | 02:43:54 | 18 s | 1705.00462 ok；1911.11966 再次 FAIL |

首轮还有 3 次 curl 瞬时错误（2 次 600 s 超时、1 次连接超时），都靠脚本自带的续传循环在同一轮内恢复，最终大小与 Content-Length 一致。1705.00462 首轮失败是因为 arXiv API 查询超时（URLError），重试一次成功。日志见 `data/fetch_logs/heldout_fetch_round1.log` 和 `heldout_fetch_round2_retry.log`。

## 2. 失败清单
| arXiv id | 任务 | 原因 | 证据 |
|---|---|---|---|
| 1911.11966 | H13（3 篇中的 1 篇） | **已撤稿**。最新版 v2 是 withdrawal 版本，`export.arxiv.org/pdf/1911.11966v2` 返回 HTML 404，所以脚本报 `AssertionError('not a pdf')`。属于“没有 PDF”，不是转换失败 | API 的 `arxiv:comment`：“…we would like to withdraw this submission from arXiv…”；题名 *A Survey of Mobile Edge Computing in the Industrial Internet* |

- 没有用摘要或其他文本代替。`data/papers_txt/` 里没有这篇文件，MANIFEST 里也没有对应条目
- 可选处置（需 Leader 决定，我没有执行）：(a) `…/pdf/1911.11966v1` 的 HEAD 请求返回 200 `application/pdf`，518,061 B，可以把 v1 钉为版本手动补抓。但这样冻结的是作者已撤回的文本，而且要在 MANIFEST 里手写 `version: v1`，或请 Cole 给脚本加版本覆盖参数；(b) 在 H13 里换掉这篇论文（要改任务，并同步 gold，归 Daisy/Cole）；(c) H13 按 2 篇运行，或标记为排除
- 脚本行为备注（不算 bug，供 Cole 参考）：`latest_version()` 总是取最新版本，撤稿论文的最新版没有 PDF。临时文件名 `*.part.<pid>` 带进程号，跨进程重启时不会续传上一次的 `.part`，只会重新下载；本次没有因此丢失数据。404 的 HTML 残片 `.part` 我已手动删除

## 3. 清单与存储
- `data/MANIFEST.json`：32 条 dev 条目保持不变（逐条比对一致），新增 115 条 held-out 条目，共 147 条，sha256 `b045bfeb…fb27e`。每条记录 `url`（arxiv.org/pdf/<id><ver>）、`fetched_via`（export 镜像）、`version`、`pdf_sha256`、`txt_sha256`、`pdf_bytes`、`pages`、`words`、`tool`、`fetched=2026-11-26`。68 篇不是 v1，已钉住具体版本
- dev 与 held-out 的论文 id 没有重叠（0/116）
- 大文件不进 git（按 `.gitignore`），只保留在 Venus 我的会话目录 `a9h/repo/data/`：
  - PDF：115 个，396.3 MB（396,336,808 B）
  - 文本：115 个，6.64 MB（6,643,666 B）
- **注意**：Cole 运行目录下的 `data/papers_txt/` 里还没有这批 held-out 文本。正式跑 held-out 前，需要把我目录里的 115 个 txt 复制过去（按 `txt_sha256` 校验），或在他的目录重新运行 fetch（会再下载约 400 MB，耗时约 2.5 h）。由 Leader 决定怎么做

## 4. 文本长度分布：held-out 与 dev 对比（成本重估用）
单篇论文（仅成功的论文；字符数取 UTF-8 解码后的文本长度）：

| 指标 | dev（32 篇） | held-out（115 篇） | held-out/dev |
|---|---|---|---|
| 词数 中位数 | 7,247 | 8,408 | 1.16× |
| 词数 均值 | 7,734 | 9,184 | 1.19× |
| 词数 p25 / p75 | 6,048 / 9,410 | 6,492 / 11,069 | |
| 词数 min / max | 2,799 / 14,260 | 634 / 22,149 | |
| 字符 均值 | 48,796 | 56,995 | 1.17× |
| 页数 中位数（max） | 10.5（20） | 13（49） | |
| PDF 总量 | 45.8 MB | 396.3 MB | |

按任务计（同一任务内全部论文合计）：

| 指标 | dev（8 任务） | held-out（30 任务） |
|---|---|---|
| 每任务论文数 | 3–5，共 32 篇 | 3–5，共 116 篇（中位 4） |
| 每任务字符 中位数 | 187,532 | 198,737 |
| 每任务字符 均值 | 195,186 | 218,481（1.12×） |
| 每任务字符 max | 294,936 | 472,417 |
| 每任务词数 max | 47,797（D08） | 78,900（H30） |

- held-out 平均每任务的文本量约是 dev 的 1.12 倍。有 8 个任务的词数超过 dev 最大值（D08 的 47.8k 词）：H03 51.9k、H10 50.8k、H11 58.6k、H12 50.3k、H16 50.2k、H17 58.1k、H23 51.7k、H30 78.9k。其中 H30 约为 D08 的 1.65 倍。
- 粗略外推（只按文本量线性外推，不是实测）：dev 上 skill v1 每次运行 0.086 CNY、bare 0.128 CNY。乘以 1.12 后，每次运行约为 v1 0.10 CNY、bare 0.14 CNY。30 任务 × 3 次重复 × 2 条件约 90×(0.10+0.14) ≈ 22 CNY。两点提醒：成本不一定随文本量线性增长，因为 agent 不一定读完整篇；dev 的成本是在 max_turns=30 下测得的，D1 已改为 60 轮，bare 的成本可能明显更高。大任务（H30 等）可能逼近单次运行 0.60 CNY 的上限，建议先单独 pilot 一次 H30
- 异常短文本：1704.07483（*Continuously Differentiable Exponential Linear Units*，Barron），2 页，634 词。我检查了文本开头，内容是完整正文（原文本身就是 2 页短文），不是转换失败

## 5. Type-A 核对
- N/N：115/116 篇有 PDF、txt 和 MANIFEST 条目；1 篇失败，原因已列出
- 每篇 PDF 大小都与服务器 Content-Length 一致（由脚本判定），文件头都是 `%PDF`
- MANIFEST 能正常解析；dev 条目没有变化
- 本报告不判断 held-out 任务的质量或难度
