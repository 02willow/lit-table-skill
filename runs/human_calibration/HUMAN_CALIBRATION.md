# 人工校准复核（C6 / J1）：独立复算、预注册门槛与写作口径

复核日期：2026-12-03　·　复算脚本：`analyze_human_calibration.py`　·　全部数值：`calibration.json`
输入快照：`rating_sheet_filled.csv`（与 `tasks/.../inputs/rating_sheet_merged.csv` 逐字节相同，sha256 `668f7560…9850fa3`）

---

## 0. 结论先行

1. **用户报的每一个量都能独立复现**：13 项指标在用户报告的精度（3 位小数）上全部一致，混淆矩阵逐格相同（见 §2）。没有任何一处需要修正。
2. **预注册门槛不是「人-人 κ ≥ 0.6」**。`CLAIMS.md:52` 写的是「SCR（LLM 评审）与人工 J1 的 κ ≥ 0.6，**或**在人工子集上同样复现了 ΔSCR > 0」。`PROTOCOL.md:36` 把 0.6 挂到「评审员间 κ」上，是**文档内部口径错误**，不能据此宣布门槛已满足。
3. **C6 判定：数据支持（限方向）**。κ 分支未达标（0.384164 < 0.6 / 严格口径 0.240000）；Δ 分支达标（+0.386553，95% CI [+0.226239, +0.550007]），但它的估计量是 per-cell 严格 yes 份额，不是 per-task strict SCR。
4. **判官的绝对水平没有校准**：人类比判官严格得多（bare 2.5% vs 62.8%；v2 41.2% vs 77.4%），且这种偏差是**系统性降一级**（36 格更严 vs 6 格更宽，符号检验 p = 2.83×10⁻⁶），不是随机噪声。
5. 因此：**方向可用、幅度只能标 LLM 口径、绝对水平不能写成人类水平**；旧文中有十余处句子必须改（§8 逐条列出，含报告与仓库两份镜像）。

---

## 1. 输入与完整性校验

| 检查 | 结果 |
|---|---|
| 评分表行数 / 唯一 item_id | 100 / 100 |
| 两位评审都填满 | 是（空标签 0，非法标签 0） |
| item_id 全部能在答案键中找到 | 是 |
| 盲表与已填表的 item_id、quote 逐行一致 | 100 / 100 |
| 分层总体规模与 `ho_strict_scr.summary.json` 一致 | 是（2,863 格；bare 1,341 / v2 1,522） |

总体分层规模（协议常量，已核对）：bare = yes 842 / partial 418 / no 81；skill_v2 = yes 1,178 / partial 274 / no 70。

抽样实现：每条件 25 yes + 15 partial + 10 no，合计 100 格。人工标签分布：rater_A = 16/70/14，rater_B = 18/69/13，两人一致 97 格，分歧 3 格（C001 partial vs yes；C069 no vs partial；C084 partial vs yes）。共识规则取**较严标签**（`min`）；改用 A 单人或 B 单人或较宽规则，Δ 只在 +0.3866 ～ +0.3924 之间移动，结论不变。

---

## 2. 复算对照表（用户值 | 我复算值 | 是否一致）

> 本表与 §7 保留 6 位小数；正文里的 2.5% / 41.2% / 62.8% 等是便于阅读的四舍五入，**精确值以本表、§7 与 `calibration.json` 为准**。

| 量 | 用户值 | 我复算值 | 一致 |
|---|---|---|---|
| 两人都评的格数 | 100 | 100 | ✅ |
| 人-人 κ（三分） | 0.936 | 0.936170 | ✅ |
| 人-人 κ（yes/not） | 0.929 | 0.929178 | ✅ |
| 人-模型 κ（三分） | 0.384 | 0.384164 | ✅ |
| 人-模型 κ（yes/not） | 0.240 | 0.240000 | ✅ |
| 混淆矩阵（LLM 行 × 人工列） | yes 14/36/0；partial 0/30/0；no 2/4/14 | 逐格相同 | ✅ |
| LLM yes 份额 bare | 0.628 | 0.627890（842/1,341） | ✅ |
| LLM yes 份额 v2 | 0.774 | 0.773982（1,178/1,522） | ✅ |
| LLM 差值 | +0.146 | +0.146092 | ✅ |
| 人工重加权 bare | 0.025 | 0.025116 | ✅ |
| 人工重加权 v2 | 0.412 | 0.411669 | ✅ |
| 人工差值 | +0.387 | +0.386553 | ✅ |
| 差值 95% CI | [+0.226, +0.550] | [+0.226239, +0.550007] | ✅ |

用户未列、但写论文会用到的补充量：

| 量 | 值 |
|---|---|
| 人-人 κ（三分）95% CI | [0.854932, 1.0]（bootstrap 上界触顶，离散所致） |
| 人-人 κ（yes/not）95% CI | [0.813549, 1.0] |
| 人-模型 κ（三分）95% CI | [0.265147, 0.502488] |
| 人-模型 κ（yes/not）95% CI | [0.103053, 0.385246] |
| 线性加权 κ：人-人 / 人-模型 | 0.941860 / 0.438776 |
| 观察一致率 / 期望一致率（人-模型，三分） | 0.58 / 0.318 |
| 观察一致率 / 期望一致率（人-人，三分） | 0.97 / 0.53 |
| 人工更严格 / 相同 / 更宽 的格数 | 36 / 58 / 6（符号检验 p = 2.8289×10⁻⁶） |
| 判官 yes 格被人工降为 partial | 36/50 = 72%；降为 no 的 0/50 |
| 反向错误（判官 no、人工 yes） | 2 格：C033（v2, Monotonic）、C056（v2, Variant type） |
| 人工重加权 bare 的 95% CI | [0.0, 0.075347] |
| 人工重加权 v2 的 95% CI | [0.256873, 0.566465] |
| strict 口径下 1/50 vs 15/50 的 Fisher 精确检验 | p = 1.7456×10⁻⁴ |
| 宽松口径（partial 计 0.5）人工份额 | bare 0.491417 → v2 0.689737，Δ +0.198320 |

**bootstrap 说明**（用户要求的重采样单位、次数、种子）：

- 主口径：**重采样单位 = 已评单元格**，按设计的 6 个分层（条件 × LLM 判定）**层内重采样、层样本量固定 25/15/10**；B = 5,000；seed = 20261127 → Δ 95% CI **[+0.227158, +0.540105]**。
- 复核用户值所用的口径：整样本重抽 100 格（既有脚本的做法）→ **[+0.226239, +0.550007]**，与用户完全一致。
- 敏感性：按条件分层（每条件 50 格）→ [+0.225010, +0.548860]；**按 run 整群重采样（75 个 run）**→ [+0.199428, +0.556952]；正态近似（层内二项）→ [+0.227080, +0.546026]，SE = 0.081365。
- 四种口径同号、量级一致，都排除 0。**写论文建议引 [+0.226, +0.550]**（最保守的整群口径为 [+0.199, +0.557]，可作为附注）。

---

## 3. 抽样与覆盖（对应问题 5）

**结论：这 100 格确实覆盖了 bare 与 v2 两个条件，各 50 格；覆盖 27 个任务，不是 30 个。**

| 项 | 值 |
|---|---|
| 条件分布 | bare 50 / skill_v2 50 |
| 任务数（并集） | 27 |
| 分条件任务数 | bare 23 / skill_v2 25；两条件共同覆盖 21 个 |
| 未被覆盖的任务 | H02、H03、H29（总体共 30 个任务） |
| run 数 | 75 |
| 每 run 格数 | 1 格 58 个 run；2 格 11 个；3 格 4 个；4 格 2 个 |
| 列名 / 论文数 | 76 个不同 `column` 字符串、69 个 `arxiv_id` |
| 分层格数 | 每条件 25/15/10，与协议一致 |

**两点需要写进 limitation：**

1. 协议 §1 写「同一个 run 最多抽 2 格」，实际有 **6 个 run 抽了 3–4 格**（bare H15r2、H17r3、H30r2；v2 H08r2、H08r3、H09r3）。这会让格与格之间不完全独立；整群 bootstrap 把 CI 从 [+0.226, +0.550] 拉到 [+0.199, +0.557]，结论不变，但应在方法里承认。
2. `column` 76 个、`arxiv_id` 69 个只反映标签粒度（同一列名会跨论文重复），**不构成额外的抽样维度**，不要写成「覆盖 76 列」当作代表性证据。

---

## 4. 预注册门槛：逐字原文与口径裁决（对应问题 2）

**原文一（预注册证据门槛，权威）** — `03_代码仓库_可复现/docs/preregistration/CLAIMS.md:52`，§4 Minimum Convincing Evidence 第 2 条：

> 2. SCR（LLM 评审）与人工 J1 的 κ ≥ 0.6，或在人工子集上同样复现了 ΔSCR > 0。

**原文二（C6 本体）** — `CLAIMS.md:133`：

> - 预测：在 @60 下，Δ严格 SCR(S2 − B) ≥ **+0.10**。

**原文三（协议文档，口径挂错）** — `06_人工标注_已完成/human_calibration/PROTOCOL.md:36`：

> 1. 评审员间 κ（三分类，以及 yes/非 yes 二分类）。课程预注册的门槛是 κ ≥ 0.6。

同文件 `PROTOCOL.md:42`：

> - **一致（κ ≥ 0.6，且人工差值 > 0）**：在 §7 把 "We did not run the planned human calibration" 改为：两名作者盲标 100 个分层抽样的单元格，评审员间 κ = …，与 LLM 的 κ = …，人工重加权差值 = … [CI]；C6 方向成立。

**原文四（论文自己的表述）** — `paper/sections/appendix.tex:24`：

> C6 quote support & $\Delta$ strict SCR $\ge +0.10$ with Holm-adjusted $p<0.05$; human $\kappa\ge0.6$ on 100 cells as the evidence bar

### 裁决

- **门槛对象是人-模型 κ，不是人-人 κ。** 依据有三：`CLAIMS.md:52` 是预注册正文；`appendix.tex:24` 复述为 "human κ ≥ 0.6 on 100 cells"；而 0.6 若只约束两名评审之间的同意度，对「判官能否替代人」这件事没有任何约束力——那样门槛就是空转的。
- `PROTOCOL.md:36` 明确把 0.6 挂到「评审员间」；`PROTOCOL.md:42` 的括注沿用这一口径（同段只并列报告两个 κ，不分别给门槛）。这是**文档一致性缺陷**，不影响数据，但**不能拿 0.936 去宣称「预注册 κ 门槛已满足」**——那是用「两人互相同意」替换「判官像不像人」，是无效论证。
- 因此 C6 的证据要求：**按预注册的析取式，已满足其中一条（Δ 分支）；若只认 κ 分支，则仍未满足（0.384164 / 0.240000 < 0.6）。** Δ 分支的估计量与 per-task SCR 不同（见 §7）。

---

## 5. C6 三档判定（对应问题 3）

| 组件 | 预注册要求 | 观测 | 判定 |
|---|---|---|---|
| C6 本体 | Δstrict SCR(S2−B) ≥ +0.10（Holm p<0.05） | +0.199806 [0.139066, 0.267898]，Holm p = 1.0×10⁻⁶（all-runs；delivered-only 为 +0.166441 [0.117372, 0.216120]，p = 3.86×10⁻⁷） | **满足**（两种口径都 ≥ +0.10） |
| 证据门槛 a | 人-模型 κ ≥ 0.6 | 0.384164（三分）/ 0.240000（严格） | **不满足** |
| 证据门槛 b | 人工子集复现 ΔSCR > 0 | +0.386553 [+0.226239, +0.550007] | **满足（方向）**，口径为 per-cell |

### 判定：**数据支持（限方向）**

理由：C6 本体在判官口径下明确过线（两种 run 集合口径都过线），预注册证据门槛是析取式，其第二条分支被人工数据以同号、CI 排除 0 的方式满足；而这次人工复核的设计目的（`PROTOCOL.md:3`「用人工标签复核 C6 的方向」）正是方向，不是幅度。

**三条必须同时写进正文的边界：**

1. **判官绝对水平未校准。** bare 的 yes 份额：判官 62.8%，人类 2.5%；v2：判官 77.4%，人类 41.2%。判官把 72%（36/50）的 yes 格只判到人类的 partial，且**没有一个判官-yes 格被人类判 no**；反向只有 2 格。这是**系统性宽一档**，不是随机分歧（36 vs 6，符号检验 p = 2.8×10⁻⁶；平均严厉度 1.30 vs 1.02）。
2. **幅度 +0.200 只在 LLM 口径成立。** 人工口径的严格差值是 +0.387（per-cell），宽松口径（partial=0.5）是 +0.198；三个数不能互换，也不该挑一个「好看」的当唯一结论。
3. **审计只覆盖 J1（引句是否支持 value）。** J2（有用性）与 J3（忠实性）的 40 张表人工校准**仍未做**，`CLAIMS.md:48` 的 A7（「评审偏好某种风格」）因此仍然开放。不能因为这次 J1 审计而说「评审整体已校准」。

---

## 6. 建议英文表述（对应问题 3）

**主句（38 词，可直接进 §5 / Abstract 结尾）：**

> Two authors independently blind-rated 100 stratified cells (inter-rater κ=0.936). Judge–human agreement was poor (κ=0.384; humans rated 72% of judge-yes cells only partial), yet the direction replicated: reweighted per-cell strict yes rose from 2.5% to 41.2% (Δ=+0.387 [0.226, 0.550]).

（词数按空格切分 38 ≤ 45；`κ`、数字按词计。）

**一句话：哪些数字不能再用**

> 不能再把 0.564/0.764 当作「人类支持率」、把 2.5%/41.2% 当作「SCR」，也不能再写「判官与人类一致」或「人工校准未做」。

**若要两句话版本（§5 正文）：**

> Two authors blind-rated 100 stratified cells drawn from the 2,863 judged cells (inter-rater κ=0.936). The judge agrees with them only loosely (κ=0.384; 72% of its yes cells are human partial), and its absolute yes-rate is far higher, but the direction replicates: reweighted per-cell strict yes is 2.5% for bare and 41.2% for v2 (Δ=+0.387 [0.226, 0.550]). The audit therefore supports C6's sign, not its scale, and does not calibrate the judge.

---

## 7. 口径警告：per judged cell ≠ Table 1 的 per-task strict SCR（对应问题 4）

三个数不是一回事：

| 口径 | bare | v2 | 差值 | 出处 |
|---|---|---|---|---|
| **per-task strict SCR**（90 个 run 的 yes/denom 等权平均） | 0.564414 | 0.764220 | +0.199806 [0.139066, 0.267898] | Table 1 / `stats.json → C6.all_runs` |
| **per judged cell，LLM**（1,341 / 1,522 格中 yes 占比） | 0.627890 | 0.773982 | +0.146092 | `ho_strict_scr.summary.json` |
| **per judged cell，人工（分层重加权）** | 0.025116 | 0.411669 | +0.386553 [+0.226239, +0.550007] | 本次审计 |

**为什么 per-task 会把 bare 拉低 6.4 个百分点（0.628 → 0.564）**：bare 有 **7 个 run 未交付**，在 per-task 口径里按 0 计入（denom 合计 1,474，而已评格只有 1,341）；v2 只有 **1 个**未交付 run（denom 1,537 vs 已评 1,522），所以两者几乎相等（0.774 vs 0.764）。换言之，这 6.4 个百分点来自**聚合方式 + 交付失败**，不是语义差异。任何把 0.628 与 0.564 并排却不解释这一点的写法，都会让读者以为两个数在测同一件事。

**两套口径并列时的正确说法（可直接粘贴）：**

> Table 1 reports the per-task strict SCR (0.564 → 0.764, Δ=+0.200 [0.139, 0.268]). The human audit reports reweighted per-cell strict-yes shares (2.5% → 41.2%), a different estimand that weights cells rather than tasks; it confirms the sign of the difference, not the SCR values, and the bare estimate rests on a single yes cell in fifty.

**禁止写法（会被审稿人抓）：**

- ❌ "human strict SCR rose from 2.5% to 41.2%" —— 2.5%/41.2% 不是 SCR。
- ❌ "the human audit reproduces the +0.200 gain" —— 人工给的是 +0.387（严格、per-cell）或 +0.198（宽松），都不是 +0.200。
- ❌ "SCR is 0.63 for bare and 0.77 for v2" —— 那是 per-cell LLM 份额，不是 Table 1 的 0.564/0.764。
- ❌ 把 2.5% 写成「bare 几乎没有可核对出处」——它只是**一个格**（C012，Cityscapes→KITTI AP），CI 下界为 0。

---

## 8. 必须改的旧句子清单（文件:行 + 建议英文替换）

> `01_期末报告_45分/sections/*.tex` 与 `03_代码仓库_可复现/paper/sections/*.tex` 目前**逐字节相同**，两处都要改（或改一处后重新同步）。海报两处内容不同，行号分别给出。

| # | 文件:行 | 现文（摘要） | 问题 | 建议英文替换 |
|---|---|---|---|---|
| 1 | `03_.../paper/sections/abstract.tex:2`；`01_.../sections/abstract.tex:2` | "…semantic-quality findings still require human calibration." | 审计已做 | "…semantic-quality findings rest on a judge that ranks cells like humans but grades them one step higher (κ=0.38)." |
| 2 | `paper/sections/intro.tex:7`；`01_.../sections/intro.tex:7` | "An uncalibrated LLM judge found quotes more often sufficient…" | 「uncalibrated」过于笼统，读者无法判断偏差方向与大小 | "An LLM judge that agrees only loosely with humans (κ=0.38; one grade stricter in 36 of 100 cells) found quotes more often sufficient and tables less useful (4.66 to 4.21)." |
| 3 | `paper/sections/results.tex:15`；`01_.../sections/results.tex:15` | "These are findings of an uncalibrated judge from the agent's model family; C6's human-evidence requirement remains unmet." | 后半句已不成立（Δ 分支满足）；且须交代 κ | 用 §6 主句 + "C6 therefore holds in direction, not in absolute scale." |
| 4 | `paper/sections/limitations.tex:6`；`01_.../sections/limitations.tex:6` | "Semantic ratings use deepseek-flash, the agent's model family, without the planned human calibration" | 审计已做，且方向偏宽 | "Semantic ratings use deepseek-flash, the agent's model family; a 100-cell blind audit found low judge–human agreement (κ=0.384) and a much stricter human yes-rate, so judge-scale levels are not human levels." |
| 5 | `paper/sections/statements.tex:5`；`01_.../sections/statements.tex:5` | "No human audit of the LLM-judge labels was done." | 事实已变 | "Two team members independently blind-rated 100 stratified cells after the main analyses; the audit, its three disagreements and its limits are reported in §5." |
| 6 | `paper/sections/results_tables.tex:43`；`01_.../sections/results_tables.tex:43` | "…human calibration not done" / "evidence incomplete" | 同上 | 证据列改为 "human audit κ=0.38; direction confirmed"；判定列改为 "direction only" |
| 7 | `paper/sections/appendix.tex:24`；`01_.../sections/appendix.tex:24` | "human κ≥0.6 on 100 cells as the evidence bar" | 只写了门槛，没写结果 | "…(observed κ=0.384; the disjunctive Δ>0 branch was met instead)" |
| 8 | `03_.../poster/poster.tex:57` | "Strict quote support 0.564 → 0.764 (LLM judge, uncalibrated)." | 海报无空间展开，但需给 κ | "(LLM judge; human audit κ=0.38, direction confirmed)" |
| 8b | `02_海报_10分/poster.tex:64` | 同上 | 同上 | 同上 |
| 9 | `03_.../README.md:82` | "\| LLM judge \| deepseek-flash … (uncalibrated) \|" | 改为可核查的数字 | "\| LLM judge \| `deepseek-flash`, … (human audit: κ=0.384 vs two raters) \|" |
| 10 | `03_.../README.md:167` | "\| strict quote support (LLM judge, uncalibrated) \| 0.564 …" | 同上 | "(LLM judge; human audit κ=0.384)" |
| 11 | `03_.../README.md:67` | "The uncalibrated judge marked 16/27 v2 Year cells…" | 判官判定当成事实 | "The judge marked 16 of 27 v2 Year cells as not stating the year — a judge-scale count (κ=0.384 against humans), not a human count." |
| 12 | `03_.../poster/README.md:4`；`02_海报_10分/README.md:4` | "one limitation (uncalibrated LLM judge)" | 同上 | "one limitation (judge–human agreement κ=0.38)" |
| 13 | `03_.../analysis/FINDINGS.md:57` | C6 行注 "LLM 评审未经人工校准" | 需更新 | "已做 100 格 J1 复核：方向成立、绝对水平偏宽（κ=0.384）" |
| 13b | `03_.../analysis/FINDINGS.md:349` | 证据表 "**缺失**：…" | 需更新为已做/仍缺什么 | "已完成 100 格 J1 复核（方向成立，κ=0.384）；40 张表 J2/J3 校准仍缺失" |
| 14 | `03_.../analysis/NARRATIVE_REPORT.md:105` | "必须加限定：'LLM-judged (uncalibrated) strict support rose from 0.56 to 0.76'" | 需更新 | "LLM-judged (κ=0.384 vs human) strict support rose from 0.56 to 0.76; the human audit confirms the direction only." |
| 14b | `03_.../analysis/NARRATIVE_REPORT.md:110` | 把「人工校准」列为未来工作 | 部分已完成 | 改为「J2/J3 的 40 张表人工校准仍未做」 |

**不需要改的**：`CLAIMS.md:133`（C6 本体）、`RUBRIC.md:34–51`（评审与校准方案本身）、`PROTOCOL.md` 的抽样与标注规则。`CLAIMS.md:44` 的 A3 区分手段「人工校准 J1 的 κ」现在有数了（0.384），可在正文引用，不必改预注册文本。

**改完记得重编**：`01_期末报告_45分/main.pdf` 与海报 PDF 是已编译产物，源码改后不会自动更新；提交前重新跑一遍 LaTeX，并用 `NUMBERS_TRACE.md` 核对新增的 κ 数字确实出现在正文里。

---

## 9. 这次审计仍然不能支撑的主张

1. **J2 / J3 的校准**：只标了 J1（引句支持）。「判官说 v2 的表更没用（4.66→4.21）」仍是未校准的判官判断；`CLAIMS.md:48` 的 A7 仍开放。
2. **绝对支持率**：判官的 0.564/0.764 不能当人类支持率；人类的 2.5%/41.2% 也不能当 SCR。
3. **精度**：100 格、bare 只有 1 个人工 yes 格；这是方向性审计，不是对 2,863 格的精确估计。
4. **可推广性**：单数据集（ArxivDIGESTables 的 held-out 30 题）、单模型（deepseek-flash）、单评审族；两名评审同组、非独立第三方。
5. **「人-人 κ 高 = 标注正确」**：0.936 只说明这套规则可复现，不说明规则本身捕捉到了「支持」的全部含义。

---

## 10. 复现

```bash
cd a9/pkg/03_代码仓库_可复现/runs/human_calibration
python3 analyze_human_calibration.py            # 默认：本地快照 + 协议答案键
# 或显式指定原始输入：
python3 analyze_human_calibration.py \
  --sheet ../../../../../tasks/c19f89c9-b75f-4260-a811-ecf0e5dc9d65/inputs/rating_sheet_merged.csv \
  --key ../../../06_人工标注_已完成/human_calibration/key_DO_NOT_OPEN.csv \
  --out calibration.json
```

- 默认路径按仓库根自动解析；缺省时回退到本目录的 `rating_sheet_filled.csv` 快照。
- 随机性只有 bootstrap：`--bootstrap 5000 --seed 20261127`，与协议抽样种子一致。
- `calibration.json` 内含：输入 sha256、全部 κ（含 CI、po/pe、边际分布）、混淆矩阵、逐层人工标签计数、四种 bootstrap 口径、Fisher/符号检验、覆盖分布、C6 判官侧数字。
- 校验锚点：`inter_rater.three_way.kappa = 0.936170`、`human_vs_llm.three_way.kappa = 0.384164`、`shares.human_reweighted_share_yes.diff = 0.386553`。任何重跑只要这三项变了，就说明输入被动过。

---

## 附：本次复核发现的两处文档问题（不改既有文件，仅记录）

1. `PROTOCOL.md:36/42` 把预注册的 0.6 门槛挂到「评审员间 κ」，与 `CLAIMS.md:52`、`appendix.tex:24` 不一致。**建议**：在 `PROTOCOL.md` 该行加一句「0.6 指人-模型 κ；评审员间 κ 仅作标注可信度报告」，避免以后有人用 0.936 误判门槛通过。
2. `PROTOCOL.md:8` 的抽样描述称「同一个 run 最多抽 2 格」，实际有 6 个 run 抽了 3–4 格。**建议**：改为「最多 4 格」或在方法中如实报告，并在 bootstrap 里用整群口径做敏感性（本报告已做）。