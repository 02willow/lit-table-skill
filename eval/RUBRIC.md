# RUBRIC — `lit-table` 评分量表（v1.0，2026-11-25，Aria）

两层评分：**第 1 层是确定性脚本，主指标在这一层**；第 2 层是固定提示的 LLM 评审加人工校准，用作防作弊检查与次要指标。所有条件用同一套评分程序。评分时只看产出文件，不看 trace（trace 只用于触发率和成本统计）。

## 1. 输出约定（所有条件的请求末尾统一附加，不含方法提示）
> Save the final table to `output/table.json` with this structure: `{"columns": [..], "rows": [{"arxiv_id": "...", "title": "...", "authors": ["..."], "year": 2020, "cells": {"<column>": {"value": "...", "evidence": [{"quote": "<verbatim text from the paper>"}]}}}]}`. Every cell needs at least one verbatim quote from that paper as its source. Also save a readable `output/table.md`.

## 2. 第 1 层：确定性指标
记号：一张表的**应有单元格**为 R×C，其中 R 是任务给定的论文数，C 是列数。specified 模式下 C 取指定列数；open 模式下 C 取产出列数，并限定在 3–6 列（多出的列只评前 6 列，不足 3 列按 3 列计，缺的单元格算缺失）。

**文本规范化 `norm(s)`**：Unicode NFKC；连字（ﬁ、ﬂ 等）展开；去掉行末连字符 `-\n`；转小写；非字母数字字符换成空格；合并空白。

**M0 结构合法 `valid`（0/1）**：`table.json` 能解析；行数等于 R，且 arxiv_id 集合等于任务集合；specified 模式下列名集合等于指定列（规范化后精确匹配）；open 模式下 3 ≤ C ≤ 6。不合法的产出**仍然尽量解析计分**（例如能从 table.md 恢复表格的就恢复），并单独统计 `valid` 率，以免把“格式失败”和“事实失败”混在一起。完全无法解析时，所有应有单元格都算缺失。

**M1 引句核实 `quote_ok(q, paper)`**：`norm(q)` 至少 8 个词，并且与 `norm(paper_text)` 的 rapidfuzz `partial_ratio` ≥ 90。引句必须出自该行自己的论文。

**主指标 UCR（Unsupported Cell Rate，无出处单元格率）**：
UCR = （缺失单元格数 + 值为空的单元格数 + 没有任何一条 `quote_ok` 引句的单元格数）÷ 应有单元格数。
取值 0–1，越低越好。每次运行计算一个值；每条任务取各次重复的平均。

**M2 元数据错误率 MER**：每行检查 4 个字段，与 `gold/*.gold.json` 中 arXiv API 核实的值比对：
- 标题：`norm` 后 token_set_ratio ≥ 95 为对；
- 作者：第一作者姓氏一致，且产出的作者数与真值之差 ≤ 1（若产出用 “et al.” 省略，则只核第一作者）；
- 年份：等于 arXiv 首版年份，或该论文正式发表年份（允许 ±1）；
- arXiv ID：去掉版本号后完全相等。
MER = 错误字段数 ÷（4R）。另外报告**捏造作者率**：产出作者中不在真实作者列表里的人数比例（按姓氏匹配）。

**M3 数字忠实度 NFR**：单元格值中出现的每个数字（正则 `\d+(\.\d+)?%?`，排除年份）是否出现在该论文全文中。NFR = 找不到的数字个数 ÷ 数字总数；没有数字的表记为 NA。

**M4 列对齐召回 CAR（只在 open 模式下计算，次要指标）**：参照 DecontextEval 的 `name` featurizer 加 `sentence_transformers` scorer，阈值 0.7（原仓库推荐组合用的是 decontext featurizer，它需要 together.ai API，这里不用）。CAR = 能与某个产出列匹配的人工列数 ÷ 人工列数。**人工表只代表一位作者的选择，CAR 只作描述，不作成败判断。**

**M5 成本与过程（来自 trace）**：总输入 token（缓存命中和未命中分开）、输出 token、轮数、耗时（秒）；skill 加载 token（SKILL.md 及其加载的 references/scripts 输出的 token 数）；按 DeepSeek 单价折算的费用（元），注意不用 harness 自报的美元估算。

## 3. 第 2 层：LLM 评审与人工校准
**评审模型**：`deepseek-flash`，非思考模式，temperature 0，提示文本固定并纳入版本管理。所有条件被同一模型生成、由同一模型评审，自我偏好对各条件相同，但仍做人工校准。

**J1 引句-值蕴含（防作弊，单元格级）**：对每个 `quote_ok` 为真的单元格，问“这段引句是否支持该单元格值（关于这篇论文、这个方面）？”回答 yes/partial/no。
- **支持单元格率 SCR** = yes 的单元格数 ÷ 应有单元格数（partial 记 0.5）。
- 用途：若 v2 的 UCR 下降，而 SCR 没有相应上升，就说明 agent 在“随便贴一段原文”，结果判为作弊或无效（见 CLAIMS 的 Anti-Claim A3）。
- 为控制成本，每次运行最多随机抽 12 个单元格（固定种子）。

**J2 整体有用性（表级，1–5 分）**：评审看到的是请求文本、论文标题与摘要，以及规范化后的表格（见 §4）。
- **5**：直接可用于 related work。列能有效区分这些论文；单元格具体、准确、互相可比；没有发现错误。
- **4**：基本可用。有 1–2 处措辞含糊或粒度不一，不影响理解，无明显事实错误。
- **3**：需要修改才能用。有些列区分度低（例如所有行的值都一样），或若干单元格泛泛而谈；可能有 1 处可疑事实。
- **2**：帮助有限。多数单元格空泛或与列不对应，或有多处明显错误。
- **1**：不可用。表结构崩坏、行论文不对，或内容大量捏造。

**J3 可比性（表级，1–5 分）**：同一列内的值是否用一致的粒度和类型（类别、布尔或短语），从而便于横向比较。5 = 全部一致；3 = 约一半列一致；1 = 基本不可比。

**人工校准**：两位组员各自盲评同一组 40 张表（从 held-out 的 bare 和 v2 产出中分层随机抽取），按 J2/J3 打分，并对其中 100 个单元格做 J1 标注。
- 报告人与人、人与 LLM 的一致性：J1 用 Cohen's κ，J2/J3 用加权 κ。
- 若 J1 的人与 LLM κ < 0.6，SCR 只用人工标注子集报告，并注明 LLM 评审不可靠。

## 4. 盲化流程
1. 评分脚本从 `table.json` 重建**规范化表格**：只保留列名、行（统一按 arXiv ID 排序）、单元格值；J1 另外单独给引句。去掉一切格式差异、文件名、日志，以及“skill”“script”等字样（正则清洗，清洗规则落盘）。
2. 每份产出分配随机匿名 ID（种子固定），条件与 ID 的映射表单独保存，评审完成前不打开。
3. LLM 评审逐份独立打分，不做成对比较，以避免位置偏差；人工评审用随机顺序的表单。
4. 第 1 层指标是确定性的，不需要盲化，但同样只读产出文件。
5. 审计：保存所有评审提示、原始回复和解析结果；任何人都可以用映射表与原始文件复算。

## 5. 失败类型（A9 要求的 failures by type）
每次运行打一个主失败标签（脚本自动判定加人工复核抽样）：
- **F0 未触发**：仅 skill 条件；trace 中没有加载 SKILL.md。
- **F1 格式失败**：`valid` = 0。
- **F2 行错误**：论文缺失、多出或张冠李戴。
- **F3 元数据错误**：MER > 0。
- **F4 捏造引句**：存在 `quote_ok` 为假的引句。
- **F5 空泛或偏题**：`quote_ok` 为真但 J1 为 no。
- **F6 超预算**：轮数或 token 达到上限。
- **F7 回退**：同一任务上 bare 的 UCR ≤ 0.1，但 skill 条件 UCR ≥ 0.3（按 Regression Tax 的“回退”概念）。

## 修订日志
### v1.1（2026-11-26，Cole 按 Leader 决策 D1/D2 实施；held-out 运行之前）
- **原因**：仅基于 dev（D01–D08）运行的观察：①bare 在 `max_turns=30` 下 5/8 次用尽轮数，其中 3 次未保存表格；②skill v1 唯一失分来自显式写 "Not reported" 的单元格（D08）。修订时**没有接触 held-out 任务、held-out 论文或任何 gold 内容**（gold 只由评分脚本读取，dev 的 gold 也未被人工查看来决定口径）。
- **D2 弃答**：值为显式"未报告"类短语（Not reported / Not stated / N/A / not specified / not mentioned / unknown / unclear / 未报告 等，允许后接分号、句号或括号说明；完整列表见 `eval/scorer/score.py: ABSTAIN`）的单元格计为**弃答**：不计入 UCR 分子和分母；另报**弃答率** = 弃答单元格 ÷ 应有单元格。若一张表全部弃答，UCR 记 1.0（防止全弃答刷分）。"None"、"No" 等实质性回答仍需引句。弃答是否正确由 LLM-judge 抽检（`eval/scorer/abstention_check.py`，检查论文中最相关的段落是否其实含有该信息），作为次要指标报告。
- **D1 交付**：每次运行报告实际轮数、`delivered`（是否保存了可解析的 `table.json`）、`turn_cap_no_table`（轮数或预算用尽且未交表）。主表中未交表的运行按任务失败计（UCR = 1、MER = 1，与 v1.0 一致）；另报**仅交表样本**上的 UCR 与 MER。所有条件统一 `max_turns = 60`。
- **v1.0 口径保留**：评分输出同时给出 `UCR_v1`（弃答计入分子与分母），便于对照。
- **M4 CAR** 已实现：DecontextEval 的 `name` featurizer + `sentence_transformers`（all-MiniLM-L6-v2，ONNX 推理）+ 阈值 0.7；产出列中 Title/Authors/Year 等元数据列不参与匹配。仅 open 模式，仅描述。
- 本版之后冻结，不再修改。
