# TASKS_SPEC — `lit-table` 评测任务集（v1.0，2026-11-25，Aria）

## 1. 任务定义
每条任务给 agent 3–5 篇真实 arXiv 论文和一句学生口吻的请求。agent 要产出一张**带出处的文献对比表**：每行一篇论文（含标题、作者、年份、arXiv ID），每列一个比较方面，每个单元格附至少一段原文引句作为出处。

## 2. 数据来源
- 数据集：ArxivDIGESTables（Newman et al., EMNLP 2024）高质量子集 `tables.jsonl`，共 2,228 张表。许可证：ODC-BY（取自 HF 数据集 README）。
- 获取方式：`https://hf-mirror.com/datasets/blnewman/arxivDIGESTables/resolve/main/tables.jsonl`。huggingface.co 直连在本环境不可达，镜像文件的 sha256 为 `90a80e645e3050041e635c188ac64c666a6debc533fb8bcc6b041dc3045f18d1`，与 HF 官方 LFS oid 一致（见 `provenance/tables.jsonl.sha256`）。
- 表中每行论文只有 Semantic Scholar corpus_id。我们用 S2 Graph API `paper/batch` 映射到 arXiv ID，再用 **arXiv API 逐一核实**：572 个 ID 全部存在。核实时取得的标题、作者和发表日期存于 `provenance/arxiv_verified.json`，作为元数据评分的金标准。

## 3. 抽样方法（可复现，随机种子 `20261125`）
脚本：`provenance/sample.py` → `pick.py` → `build.py`。
1. **资格过滤**（2,228 → 419 张）：3–5 行、3–6 列；行全部是被引论文（排除来源论文自身那一行）；单元格平均长度 ≤60 字符；纯数字单元格 <50%；空单元格 <30%。最后两条排除以实验数字为主的结果表，因为那类表靠抄表格，不靠理解论文。
2. 用 `random.Random(20261125)` 打乱资格池，取前 220 张；保留所有行都能映射到 arXiv 的表，剩 184 张。
3. 按打乱后的顺序逐张检查：所有 ID 经 arXiv 核实；同一表内论文不重复；标题不含公式占位符；与已选任务**不共享任何论文，也不共享来源论文**。前 30 张进 held-out，接下来 8 张进 dev。
4. `aspect_mode` 按序号交替：奇数号为 `open`（agent 自定列），偶数号为 `specified`（请求中给出人工表的列名）。请求模板从中英文各 3 种模板中用同一种子随机选取。

## 4. 统计
| 集合 | 任务数 | 论文总数 | 3/4/5 篇 | open/specified | 学科分层（来源论文主类别） |
|---|---|---|---|---|---|
| held-out | 30（H01–H30） | 116 | 11/12/7 | 15/15 | CV 10、ML/其他 10、网络与信号 9、NLP 1 |
| dev | 8（D01–D08） | 32 | 3/2/3 | 4/4 | CV 3、NLP 2、ML/其他 2、网络与信号 1 |

NLP 只有 1 条 held-out，因为抽样不按学科分层。报告中按学科做的子组分析只能作为探索性分析。

## 5. 文件
- `tasks/heldout/Hxx.json`、`tasks/dev/Dxx.json`：`request` 是**唯一传给 agent 的文本**；`expected_aspects` 是人工表的列名，open 模式下**不得**传给 agent；`source.tabid` 是数据集中的表 ID。
- `tasks/index.csv`：全部任务一览。
- `gold/Xxx.gold.json`：人工参考表、行论文的核实元数据、表格标题、正文引用段落。**只供评分脚本读取**。
- `provenance/`：抽样脚本、划分结果 `split.json`、arXiv 核实记录、数据文件哈希。

## 6. 运行时输入（Cole 实现，本轮未执行）
- 每条任务的工作目录预置 `papers/<arxiv_id>.txt`：用固定版本工具把 arXiv PDF 转成纯文本，转换一次后冻结，记录哈希。**所有条件都提供相同文件。**
- 网络设定待最小验证后定（见 `idea/VALIDATION_PLAN.md` §3）：默认所有条件都允许网络访问；若最小验证显示 bare 在“本地全文”设定下几乎不出错，则改用“只给 ID、需自行获取”设定。
- 所有条件的请求末尾附加相同的**输出约定**（见 `RUBRIC.md` §1），保证可解析；约定不提示任何方法。

## 7. 隔离规则（防泄漏）
1. skill v1 的编写、v1→v2 的修订、提示措辞调试、评分脚本调试，**只能用 dev 任务**（D01–D08）。
2. held-out 与 dev 之间无共享论文、无共享来源论文；`pick.py` 断言通过，校验脚本输出 `paper overlap set()`、`source overlap set()`。
3. skill 文件（SKILL.md、scripts、examples）不得包含 held-out 论文的 ID、标题，或 gold 表的内容。冻结 v2 前用脚本 grep 检查，结果落盘到 `eval/leak_check.txt`。
4. held-out 只在 v1 和 v2 都冻结（git commit 哈希记录在运行日志里）之后批量运行一次；中途不得根据 held-out 结果改 skill。若必须修改，另开 v3，并在报告中说明 v3 不是 held-out 意义上的结果。
5. agent 的工作目录中不放 `gold/` 与 `tasks/*.json`，只放请求文本和 `papers/`。
6. 污染风险：这些论文和人工表都公开，可能在 DeepSeek 的训练数据里，这对所有条件相同，不影响配对比较，但会拉高绝对分数。报告中注明。
