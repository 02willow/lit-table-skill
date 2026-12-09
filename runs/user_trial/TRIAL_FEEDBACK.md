# lit-table 试用反馈：论文对比表盲评记录

> **来源说明（转写者加，非原文）**：这是一位**组外同学**（非本课题成员）按本仓库公开 `README.md` 独立安装 `lit-table`、由工具生成对比表后，做闭卷格级盲评留下的记录。本文件是 `lit-table试用反馈.docx` 的逐字转写，原件保存在同一目录且字节未改动。日期以文件为准：文件修改时间为 2026-12-03（文档内无自述日期；元数据是 `python-docx` 生成时的占位值，不可当真实日期）。原件未提及姓名、机构或提交日期，本文件一律不补（not stated in the source）。

## 一、试用背景

按 README 独立安装 lit-table 后，选取 3 篇研究 agent skill 评测的论文，由工具生成一张 3 篇 × 3 列（Research question、Evaluation method、Main finding）的对比表。三篇论文分别为：

1. SkillsBench: Benchmarking How Well Agent Skills Work Across Diverse Tasks（arXiv: 2602.12670）
2. Counterfactual Trace Auditing of LLM Agent Skills（arXiv: 2605.11946）
3. A Framework for Evaluating Agentic Skills at Scale（arXiv: 2606.17819）

## 二、评价口径

本次抽查采用闭卷判断：把论文 PDF 关掉，只看格子里附的英文引文和对应概括，判断仅凭这段引文能否推出概括中的每个关键点。结论分为三档：完全支持、部分支持、不支持。若某个关键点只有翻到原文或表格才能确认，即使概括本身属实，这段引文也只能算部分支持。

## 三、抽查结果

| 论文 | 选的列 | 判断 | 判断依据（仅凭格内引文） |
|---|---|---|---|
| SkillsBench: Benchmarking How Well Agent Skills Work Across Diverse Tasks | Main finding（主要发现） | 完全支持 | 引文原句为 “Curated Skills raise the average pass rate from 33.9% to 50.5% (+16.6 percentage points; 25.5% normalized gain), with configuration-level gains ranging from +4.1 to +25.7 pp.” 概括中的主体（Curated Skills）、指标（average pass rate）和两个数字（33.9%、50.5%）都在引文内，无需翻表格即可得出。 |
| Counterfactual Trace Auditing of LLM Agent Skills | Evaluation method（评测方法） | 完全支持 | 两段引文分别覆盖：with/without-skill 成对轨迹、目标阶段对齐、输出结构化 SIP 标注，以及在 SWE-Skills-Bench 上用 Claude 跑 49 个软件工程任务。概括的每个关键点都能在引文内找到。 |
| A Framework for Evaluating Agentic Skills at Scale | Research question（研究问题） | 完全支持 | 引文为 “given a newly created skill, how can one determine whether it improves performance on the tasks it is intended to support?”，直接覆盖了“新写的 skill”和“目标任务上的表现”两个关键点。 |

按同一闭卷口径顺带复核了其余 6 格，关键点（87 tasks / 18 configurations、522 SIP、+0.3 percentage points、500 skills / 1,000 tasks / 19 configurations）也都写在各自引文片段里，没有需要翻原文才能确认的硬信息。

## 四、使用感受

三行对比看下来，三篇论文的定位区分得比较清楚：SkillsBench 是大规模基准，看 skill 整体能不能提升通过率；Counterfactual Trace Auditing 是轨迹级反事实审计，看 skill 具体如何改变 agent 行为（通过率几乎没变，但挖出 522 个行为影响模式）；第三篇是面向 skill 作者的规模化流程，为新写的 skill 生成任务和评分标准。

最实用的一点是每格都附了英文原句，概括里的主体、数字和条件不用翻 PDF 就能在引文里直接核对，闭卷判断比较省事。

容易混淆的是第一篇和第三篇都在做“大规模评测”，第一次看需要回到 Research question 列才能分清：一个是通用效能评估，一个是针对单个新 skill 的作者视角评估。

两个可以再留意的小地方：一是第三篇的 500 在正文里是 “approximately 500”，表格直接写成了 500，严谨口径上可以加个“约”字；二是引文基本都取自摘要，想了解具体模型、数据集和指标细节，仍然需要回到原文。

## 转写说明（转写者加，非原文）

- 转写方式：按原文档正文顺序逐段转写，段落文字、标点与引号一律照抄；仅把 Word 标题层级映射为 Markdown `##`、把编号列表映射为有序列表、把表格映射为 Markdown 表格。没有改动、合并或润色任何一句判断。
- 原文档只附了上面这张 **3 行抽查表**（列：论文 / 选的列 / 判断 / 判断依据（仅凭格内引文）），完整的 3 篇 × 3 列对比表正文未随 docx 提供。
- 计数核对（与原文一致）：论文 **3** 篇；表列 **3** 列（Research question、Evaluation method、Main finding）；格数 **3 × 3 = 9**；抽查表 3 格均为「完全支持」，其余 6 格的关键点据「三、抽查结果」第二段亦均在引文内，合计 **9/9** 完全支持。
- 原件校验：`lit-table试用反馈.docx`，42,454 字节，SHA-256 `4473c986d3570f7df3cc4019cfa29e0553324701af8be8649527bb2d198173ea`；转写期间只读不写。
