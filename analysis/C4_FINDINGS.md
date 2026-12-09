# C4_FINDINGS — 第二 harness（Codex）的预注册方向检验（rsi/v1 round 2）

- 作者：Felix（结果分析），2026-11-27。依据：`idea/CLAIMS.md`（C4）、`idea/VALIDATION_PLAN.md` v1.1（§A 条件矩阵、§6 C4）、`eval/RUBRIC.md` v1.1。
- 原始数据（Type-A，Nova）：`runs/codex/cx_ho/{scores.jsonl, summary.json, index_cx_bare.jsonl, index_cx_skill_v2.jsonl, exp_id.txt}`，exp_id `aa95f4a0-fc5e-4fc9-a027-bce08b9de54c`；事实汇总 `runs/codex/C4_RAW_RESULTS.md`；试跑先例 `runs/codex/CX_SMOKE.md`。
- 派生数据：`analysis/scripts/analyze_c4.py` → `analysis/c4_stats.json`（本文所有 CI 与比值都由它确定性算出：任务级配对 bootstrap，10,000 次重采样，种子 20261126，与第一轮 `analyze.py` 同种子同口径）。
- 独立裁决：`review-stage/result_to_claim_c4.json`（模型 `deepseek-v4-pro`，非 Claude 家族，单次 API 调用，temperature 0，输入只有原始文件与脚本输出，不含我的解读）。**我没有自行给 C4 盖章**；本文 §1 的判定抄录该裁决，我的四段式分析与之方向一致。
- 样本：30 held-out × 每条件 **1 次** = 60 run。Codex CLI 0.172.0，`deepseek-flash`，`reasoning_effort=low`，`max_turns=60`，串行单进程。

## 0. 条件、exp_id 与对照表

| 代号 | 条件 | harness | 模型 / 档位 | T | 重复 | run 数 | exp_id |
|---|---|---|---|---|---|---|---|
| CX-B | Codex bare（不放 skill） | codex-cli 0.172.0 | `deepseek-flash` / `reasoning_effort=low` | 60 | 1 | 30 | `aa95f4a0-fc5e-4fc9-a027-bce08b9de54c` |
| CX-S2 | Codex + skill v2（`.agents/skills/lit-table/`） | 同上 | 同上 | 60 | 1 | 30 | 同上（两 condition 同一批次上报） |

**主表**：mean over 30 个任务值（每任务 1 次，任务值即 run 值），[任务级配对 bootstrap 95% CI]。Δ 为 CX-S2 − CX-B；比值在 `ratio` 行给出（几何均值比，仅效率指标）。

| metric | CX-B | CX-S2 | Δ / ratio [95% CI] | 来源字段 |
|---|---|---|---|---|
| delivery rate | 1.000 | 0.967 | −0.033 [−0.100, 0.000] | `summary.json → summary.cx_*.delivery_rate`；CI 由 `scores.jsonl → delivered` 现算 |
| valid rate | 0.867 | 0.967 | +0.100 [−0.033, +0.233] | `summary.*.valid_rate`；CI 由 `scores.jsonl → valid` 现算 |
| **UCR, all runs**（无表 = 1，rubric v1.1） | **0.0152** | **0.0333** | **+0.0181 [−0.0304, +0.0950]** | `summary.*.UCR_mean`；Δ/CI 见 `c4_stats.json → main.UCR` |
| UCR, delivered only | 0.0152（n=30） | 0.0000（n=29） | −0.0157 [−0.0362, −0.0017]（29 任务配对） | `summary.*.UCR_delivered_mean`；配对差见 `c4_stats.json → delivered_only.UCR` |
| UCR（rubric v1.0 口径，弃答计入） | 0.0233 | 0.0492 | +0.0259 [−0.0286, +0.1078] | `summary.*.UCR_v1_mean` |
| MER, all runs | 0.0000 | 0.0333 | +0.0333 [0.0000, +0.1000] | `summary.*.MER_mean` |
| MER, delivered only | 0.0000 | 0.0000 | 0.0 | `summary.*.MER_delivered_mean` |
| abstention rate | 0.0089 | 0.0158 | +0.0069 [−0.0078, +0.0281] | `summary.*.abstention_rate_mean`；合计 4/511 与 7/510 个单元格（`scores.jsonl → abstained, n_cells`） |
| turns | 42.07 | 38.00 | ratio **0.897** [0.820, 0.979] | `summary.*.turns_mean`；比值见 `c4_stats.json → efficiency_all30.turns`（0.897）/ `efficiency_usage_complete.turns`（0.893，28 任务） |
| input tokens | 972,354（全 30） | 649,846（全 30） | 完整 usage 的 28 任务：976,090 → 696,264，ratio **0.732** [0.597, 0.901] | `summary.*.in_tokens_mean`（= `in_hit`+`in_miss`）；比值见 `efficiency_usage_complete.in_total` |
| output tokens | 25,137（全 30） | 19,390（全 30） | 完整 usage 的 28 任务：25,866 → 20,775，ratio **0.796** [0.716, 0.888] | `summary.*.out_tokens_mean`；`efficiency_usage_complete.out` |
| cost / run（CNY） | 0.1656（全 30，偏低） | 0.1358（全 30，偏低） | 完整 usage 的 28 任务：0.1683 → 0.1455，ratio **0.854** [0.765, 0.952] | `summary.*.cny_mean` / `cny_total`；`efficiency_usage_complete.cny` |
| wall clock（s） | 均值 146.3 / 中位 120.2 | 均值 248.7 / 中位 121.3 | 剔 H30 后 均值 146.8 / 120.9，ratio 0.919 [0.758, 1.064] | `summary.rows[].sec` 现算 |
| skill trigger rate | 0.000 | 1.000（30/30） | — | `summary.*.skill_trigger_rate` |
| skill-load tokens / run | null | null | **未测** | `summary.*.skill_load_tokens_mean`（字段为 null，见 §7） |
| 引句逐字率 | 905/947 = 95.6% | 762/769 = 99.1% | — | `scores.jsonl → quotes, quotes_ok` 求和 |

**与 Claude Code（同模型，第一轮）的并列视图**——只并排放，不跨 harness 比绝对值（原因见 §4）：

| metric | CC B@60 | CC S2@60 | CX-B | CX-S2 |
|---|---|---|---|---|
| runs（重复/任务） | 90（3） | 90（3） | 30（1） | 30（1） |
| delivery rate | 0.922 | 0.989 | 1.000 | 0.967 |
| valid rate | 0.800 | 0.989 | 0.867 | 0.967 |
| UCR, all runs | 0.117 | 0.013 | 0.0152 | 0.0333 |
| UCR, delivered only | 0.048 | 0.002 | 0.0152 | 0.0000 |
| turns | 36.0 | 23.4 | 42.07 | 38.00 |
| cost / run（CNY） | 0.127 | 0.071 | 0.166 | 0.136 |
| skill trigger | — | 90/90 | — | 30/30 |

> 来源：CC 四列抄自 `analysis/FINDINGS.md` §0 主表（该表由 `analysis/scripts/analyze.py` 从 `runs/heldout/*` 算出）；CX 四列见上表。**turns 语义在两个 harness 不同**（见 §4），本表只用于并列展示，不做跨列比较。

## 1. 判定一览

| claim / 结果 | 预注册判据 | 关键结果 | 独立裁决 |
|---|---|---|---|
| **C4（主口径，预注册）** | `CLAIMS.md` C4：ΔUCR(v2 − bare) < 0 且**任务级 bootstrap 95% CI 上界 < 0**；`VALIDATION_PLAN` §6：Codex 的 ΔUCR 用 bootstrap CI，只判方向 | **ΔUCR = +0.0181，95% CI [−0.0304, +0.0950]，上界 +0.0950 > 0**。30 个任务里 25 个零差、4 个为负（H10 −0.0556、H18 −0.100、H19 −0.250、H25 −0.050）、1 个为正（H30 +1.000） | **不支持**（= 方向无法区分），confidence high |
| C4（剔除 H30，敏感性，非预注册） | 同上 | ΔUCR = −0.0157，CI [−0.0362, −0.0017]，上界 < 0；但 Wilcoxon p = 0.125，仅 4/29 任务非零 | 抄录裁决：**只作敏感性，不改变主判定** |
| 效率与成本（**探索性**，非预注册检验） | 无（C4 只检验 UCR 方向） | turns 0.897 [0.820, 0.979]；cost 0.854 [0.765, 0.952]；input 0.732 [0.597, 0.901] | 仅描述：方向与第一轮同号，幅度小得多，且达不到 E1 的阈值（§4） |

**一句话判定：C4 不支持。** 按预注册口径（全部 30 个 run，未交表的 run 记 UCR = 1），点估计与主张反号，且 CI 上界远离 0；这个反号完全来自一次 3955 s 的超时 run（H30）。剔掉它之后方向翻负、判据形式上满足，但效应量只有 1.6 个百分点、只由 4 个任务支撑。因此“Codex 上的质量效应方向”在本数据里**无法与零区分**——“不支持”与“方向无法区分”在这里是同一件事的两种写法，报告时两种都要写。

**H30 是什么失败**：**模型 API 的流式连接中断**（trace 末条为 `error`：`Reconnecting... 1/5 (stream disconnected before completion: Transport error: network error: error decoding response body)`），CLI 停在重连、此后不再产生任何 `turn.completed`（所以 `usage_complete=false`），最终被 harness 在 3955 s 处 SIGTERM（`exit_status=timeout`、`exit_code=−15`、`num_turns=42`、无 `output/table.json`；`C4_RAW_RESULTS.md` §4、`index_cx_skill_v2.jsonl`）。
**性质：模型服务/网络层面的传输失败，已确证（有 trace 原文）**。trace 显示中断之前三条 skill 脚本都已跑完，最后两条命令（`sed -n '2990,3085p' papers/2003.00982.txt`、`ls -la output`）都是瞬时命令且 exit 0，`stderr.txt` 仅 39 字节（`Reading additional input from stdin...`）、无脚本或网络报错——因此它与 skill 的内容、脚本、打包方式**没有因果关联**，也不是 agent 行为失败。证据：Venus `$A9_RUNS/cx_ho/cx_skill_v2/H30_r1/{trace.jsonl, stderr.txt}`（83 个事件，Leader 2026-11-27 读取，本机无此目录）。见 §2 的 I 段与 §7 的边界。

**独立裁决记录**：`review-stage/result_to_claim_c4.json`。模型 `deepseek-v4-pro`，**1 次调用**，temperature 0，输入 31,757 tokens（全部 cache miss）+ 输出 4,235 tokens（含 reasoning 2,646），耗时 59.7 s；输入的 6 个文件为 `CLAIMS.md`、`VALIDATION_PLAN.md`、`RUBRIC.md`、`C4_RAW_RESULTS.md`、逐 run 原始表、三口径敏感性数值表，**不含我的任何总结或引导问句**。裁决：`verdict = not_supported`、`confidence = high`，主口径取“全部 30 个任务”，并把“剔 H30 才通过”明确标为 post-hoc 的基础设施离群点剔除。花费：余额 [private] → [private] CNY，差 **0.39 CNY**（含期间其他活动，未逐项分解；单次调用本身低于 0.4 CNY），在 1.5 CNY 上限内。

## 2. C4 —— D → O → I → Imp

**D（DATA）**

1. 主指标（rubric v1.1，未交表记 UCR = 1）：CX-B 0.0152，CX-S2 0.0333，ΔUCR **+0.0181 [−0.0304, +0.0950]**，Wilcoxon 符号秩 p = 0.625（30 对中 5 对非零：4 负 1 正）。
2. 逐任务差（`c4_stats.json → per_task_delta_UCR`）：

| 任务 | CX-B UCR | CX-S2 UCR | Δ |
|---|---|---|---|
| H10 | 0.0556 | 0.0000 | −0.0556 |
| H18 | 0.1000 | 0.0000 | −0.1000 |
| H19 | 0.2500 | 0.0000 | −0.2500 |
| H25 | 0.0500 | 0.0000 | −0.0500 |
| H30 | 0.0000 | 1.0000 | **+1.0000** |
| 其余 25 个任务 | 0.0000 | 0.0000 | 0 |

3. 仅交表配对（29 任务）：0.0157 → 0.0000，Δ **−0.0157 [−0.0362, −0.0017]**，Wilcoxon p = 0.125（4 对非零，全为负）。
4. 交付：CX-B 30/30；CX-S2 29/30（H30 未交表）。McNemar 不一致对 0 : 1，精确 p = 1.0。
5. valid：CX-B 26/30（H07、H17、H21、H27 的 `valid=0`）；CX-S2 29/30（H30）。Δ +0.100 [−0.033, +0.233]。
6. MER：CX-B 0.0000；CX-S2 0.0333 —— 全部来自 H30（无表记 MER = 1）。仅交表样本两条件都是 0。
7. 弃答率：CX-B 0.0089（4/511 单元格）、CX-S2 0.0158（7/510）。
8. 过程与成本（完整 usage 的 28 个任务）：turns 41.29 → 37.07（ratio 0.893 [0.811, 0.980]）；输入 976,090 → 696,264 tokens（0.732 [0.597, 0.901]）；输出 25,866 → 20,775（0.796 [0.716, 0.888]）；成本 0.1683 → 0.1455 CNY（0.854 [0.765, 0.952]）。全 30 任务的均值因 3 个 run 的 tokens/cost 记 0 而偏低（0.1656 / 0.1358），**不可用于成本比较**。
9. 墙钟：均值 146.3 s → 248.7 s（被 H30 的 3955 s 拉高），中位 120.2 s → 121.3 s，剔 H30 后均值 146.8 s → 120.9 s（ratio 0.919 [0.758, 1.064]）。
10. 引句逐字率：CX-B 905/947（95.6%，15 个 run 至少一条不逐字）；CX-S2 762/769（99.1%，7 个 run）。
11. skill 触发：CX-S2 30/30（`skill_trigger_rate = 1.000`）；`skill_load_tokens` 两条件均为 null（未测）。
12. 工具调用构成（`index_cx_*.jsonl → tool_calls`，全批次求和，**探索性**）：`file_change` bare 97 → skill 55（每 run 3.23 → 1.83）；`command_execution` 1006 → 911（33.5 → 30.4）；`agent_message` 159 → 174（5.3 → 5.8）。
13. 首次写出可解析 `table.json` 的步序（`table_turn_exact`，同上面的“事件计数”，**探索性**）：bare 中位 26（n=30，≤15 步 2/30、≤30 步 25/30）；skill 中位 28（n=29，≤15 步 0/29、≤30 步 16/29）。

**O（OBSERVATION）**

- 主指标上的差**不是“表里的出处变好/变差”**，而是“有没有交表”：25/30 个任务两条件 UCR 完全相同，全运行口径的唯一正差来自 H30 的一次超时；全部负差来自 4 个 bare 表里各剩几个未支持单元格的任务。
- 在交表样本上，CX-S2 的 UCR 恰好为 0（29 个 run 全部 0），CX-B 只剩 0.0157；也就是说 Codex 上 bare 本身已接近地板，可下降空间约 1.6 个百分点，比 Claude Code 的交表样本（0.048）更小。
- valid 率差 +0.100 全部来自 bare 在 H07/H17/H21/H27 的无效表。这 4 个任务是 open 模式、请求以 “Choose sensible columns.” 结尾、**没有写 3–6 列上限**（`eval/tasks/heldout/H07,H17,H21,H27.json` 的 `aspect_mode` 与 request 尾部），与第一轮 §6.2(b) 完全同一组任务、同一原因。这是 rubric 对列数的约束与请求缺失约束之间的偏差，不是输出质量差异。
- 效率三项（轮数、成本、输入 token）都是 skill 更低，方向与第一轮一致，但幅度明显更小；墙钟在剔 H30 后没有可辨差异（CI 跨 1，中位数几乎相等）。
- 工具调用构成上，skill 的 `file_change` 少 43%（3.23 → 1.83 次/run），与“bare 自己写/改校验脚本”的方向一致，但这是事件计数，且没有 trace 支撑到“哪一次 file_change 是校验器”，只能算间接线索。
- 首次表出现的步序在 Codex 上**没有提前**（中位 26 → 28；≤15 步 2/30 → 0/29），与 Claude Code 上“81% 的 S2 run 在 15 轮内存表”的图景不同。两边计数单位不同（CC 是模型请求，Codex 是事件），本批不作解释，也不能据此说 skill 的交表更慢。
- 单次重复下没有任务内方差可估。参照第一轮 B@60 的任务内 SD 中位数（UCR 0.030），本批 Δ（1.6 个百分点）小于该噪声尺度。

**I（INTERPRETATION）**

- “Codex 上 skill 让出处变好”在本数据里**没有证据**；“变差”同样**没有证据**。可成立的表述只有：在可交表的前提下，skill 的表在 Codex 上没有出现未支持单元格（0/29），bare 有（0.0157），差 1.6 个百分点，4 个任务支撑，统计上与零不可区分。这与第一轮 I 段的“天花板”解释一致：bare 交表时的 UCR 已经很低，ΔUCR 主要反映交付而非出处质量。
- H30 的归因（**已确证**，有 trace 原文）：失败链是「模型 API 流式连接中断」→「CLI 停在重连、不再产生 `turn.completed`」→「harness 在 3955 s 处 SIGTERM」。属**模型服务/网络层面的传输失败**。
  - trace 末四条（`$A9_RUNS/cx_ho/cx_skill_v2/H30_r1/trace.jsonl`，共 83 个事件）：item_39 `command_execution` `sed -n '2990,3085p' papers/2003.00982.txt`（exit 0，正常返回正文）→ item_40 `command_execution` `ls -la output 2>/dev/null || true`（`total 0`，exit 0）→ item_41 `agent_message`（正文 “I've found the strongest source for the comparison: …”）→ `error`：`Reconnecting... 1/5 (stream disconnected before completion: Transport error: network error: error decoding response body)`；**没有任何 `turn.completed`**。
  - `stderr.txt` 仅 39 字节（`Reading additional input from stdin...`），无网络或脚本报错；三条 skill 脚本（`arxiv_meta.py` ×2、`verify_table.py`）在此前都已跑完，最后两条命令是瞬时命令且正常返回。
  - 因此它与 skill 的内容、脚本、打包方式都没有因果关联，也不是 agent 行为失败；把它计入 skill 条件对 UCR 的影响，是**环境噪声而非 skill 效应**。
  - 证据来源是 trace 原文（Leader 于 2026-11-27 读取该 run 目录；该目录不在本机，我本人未直接读取）。`run.json` 的 `wall_clock_s = 3955.0` 是 SIGTERM 前的墙钟；harness 端为何等到这一刻才终止，本轮未逐行核对，不影响上述性质判断。
- **轮数计数**：`run_codex.py` 把 `item.completed` 里 `agent_message`、`command_execution`、`file_change` 各算一轮，`max_turns` 也按这个计数截断。H30 的 `tool_calls`（`index_cx_skill_v2.jsonl`）是 `agent_message` 4 + `command_execution` 38 = 42，与 `num_turns = 42` 一致——所以这里的“42 轮”是 42 个事件，不是 42 次模型请求。
- 效率收益的**机制**（A9：省去自写引句校验器）本轮无法确证：只有事件计数层面的间接线索（O 段：`file_change` 3.23 → 1.83 次/run），没有 trace 派生统计，`scripts_run` 也只到脚本名。故“机制证据”仍主要来自 Claude Code 批次，Codex 只贡献“方向同号”。

**Imp（IMPLICATION）**

- 对主张：**C4 不支持**。第二个 harness 上“质量方向一致”不能写成已证事实；能写的是“交表样本上同号、幅度接近地板、全运行口径被判据否掉”。
- 对论文叙事：C4 是加分项，其结论**不改变 Primary Claim（C1 已判 not_supported）的判定**，也不与第一轮叙事冲突——第一轮从未声称 C4 成立，`paper/` 里 C4 一直是 `\todo{C4}`。它改变的是 `paper/sections/limitations.tex` 里 “one harness so far” 这句能被替换成什么（见 §8）。
- 对设计：一次 1 rep/task 的跨 harness 方向检验，在这个地板上不具备分辨力；若还要做，最小改动是每任务 ≥3 次重复（可估任务内方差、把单次传输失败的影响摊薄），并给 harness 加一个“流停滞/长时间无 `turn.completed`”的看门狗（本次失败与子命令无关，见 §1）。
- 局限（详见 §7）：1 rep/task；单次超时能翻转符号；MER/交付差异由同一个 run 造成；skill 加载 token 未测；沙箱隔离不完整；跨 harness 的 turns 语义不同。

## 3. 敏感性

三个剔除集都按同一方法重算（任务级配对 bootstrap，10,000 次，种子 20261126；`c4_stats.json → sensitivity`）：

| 任务集 | n | CX-B UCR | CX-S2 UCR | ΔUCR [95% CI] | 上界 < 0？ | 非零对（负 / 正） | Wilcoxon p |
|---|---|---|---|---|---|---|---|
| **全部 30（预注册）** | 30 | 0.0152 | 0.0333 | **+0.0181 [−0.0304, +0.0950]** | ✘ | 4 / 1 | 0.625 |
| ① 剔除 H30 | 29 | 0.0157 | 0.0000 | **−0.0157 [−0.0362, −0.0017]** | ✔（勉强） | 4 / 0 | 0.125 |
| ② 剔除 3 个 usage 不完整 run（CX-B H10、CX-S2 H10、CX-S2 H30） | 28 | 0.0143 | 0.0000 | **−0.0143 [−0.0357, 0.0000]** | ✘（上界 = 0.0000） | 3 / 0 | 0.250 |
| ③ ①②同时（= ②，见下） | 28 | 0.0143 | 0.0000 | −0.0143 [−0.0357, 0.0000] | ✘ | 3 / 0 | 0.250 |
| 仅交表配对（等价于①） | 29 | 0.0157 | 0.0000 | −0.0157 [−0.0362, −0.0017] | ✔（勉强） | 4 / 0 | 0.125 |
| 全 30，rubric v1.0 口径（弃答计入） | 30 | 0.0233 | 0.0492 | +0.0259 [−0.0286, +0.1078] | ✘ | 4 / 3 | 1.000 |
| 剔 H30，v1.0 口径 | 29 | 0.0241 | 0.0164 | −0.0078 [−0.0351, +0.0204] | ✘ | 4 / 2 | 0.563 |

怎么读这张表：

- **① 的动机要写准**：剔除的是一次**与 skill 无关的模型服务传输失败**（§1、§2），不是“skill 的问题 run”；也就是说，把它计入 skill 条件对 UCR 的影响是环境噪声而非 skill 效应。
- **① 剔除 H30**：符号由正翻负，CI 上界从 +0.0950 变成 −0.0017，判据“形式上”满足。但 −0.0017 是**刀刃**：29 个任务里 25 个零差，bootstrap 重采样中恰有 1.48% 落到全零样本（差值正好 0），2.5% 分位点因此只比 0 低一点点。把它读成“显著为负”是过度解读；读成“方向同号、幅度 1.6 个百分点、与零不可区分”才准确。
- **② 剔除 usage 不完整 run**：对 UCR **没有实质影响**（H10 的 UCR 本来就有完整评分；`usage_complete=false` 只影响 tokens 与 cost 记为 0）。真正的变化是同时去掉了 bare H10（它是 4 个负差任务之一），Δ 从 −0.0157 变 −0.0143，上界从 −0.0017 退到 **0.0000**——因为 28 个任务只剩 3 个非零，4.28% 的重采样抽不到任何非零任务，2.5% 分位点精确落在 0。所以②的上界 0.0000 是**稀疏 bootstrap 的产物**，不是“精确等于零”的估计。
- **③** 与②相同：H30 已被②包含。这说明“①②同时”没有额外信息，写报告时不必单列。
- 结论：**判据能不能通过，完全取决于去掉哪个 run**。全 30 不通过；只去 H30 勉强通过；再去掉 bare H10 又不通过。这正是“方向无法区分”的量化体现，也是为什么主判定必须用预注册口径（全部 30 个 run），而不是挑一个能通过的子集。
- rubric v1.0 口径（弃答计入 UCR）下，两个剔除集都跨零（+0.0259 与 −0.0078），结论不变：**没有任何口径给出“方向一致且可区分”的证据**。

## 4. 跨 harness 一致性

C4 问的是“效应是否迁移到第二个 harness”。答案必须拆成质量与效率两件事说，指标口径也要说清。

**质量（UCR）**

| 口径 | Claude Code ΔUCR(S2 − B) | Codex ΔUCR(CX-S2 − CX-B) | 方向 |
|---|---|---|---|
| 全运行（预注册） | −0.104 [−0.176, −0.045]，p = 2.1e−4 | **+0.0181 [−0.0304, +0.0950]**，p = 0.625 | **不一致**（符号相反） |
| 仅交表 | −0.046 [−0.085, −0.019] | **−0.0157 [−0.0362, −0.0017]** | 一致（都为负，Codex 约为 CC 的 1/3） |
| 地板（bare 交表时的 UCR） | 0.048 | 0.0152 | Codex 的地板更低 |

- 一致只在“仅交表”这一层成立；全运行层不一致，而全运行层的符号由 H30 一个超时 run 决定（§3）。
- 即便在“仅交表”层，Codex 的可用空间只有 1.6 个百分点（bare 交表时已只剩 0.0152），比 CC 的 4.8 个百分点更小；这更像“天花板更紧”，不是“skill 在 Codex 上更差”。
- 因此可写的跨 harness 结论是：**质量效应的符号在交表样本上同号，但幅度接近地板，全运行口径下预注册判据不成立**。不能写“在第二个 harness 上复现了出处质量的改善”。

**效率（只在各自 harness 内算比值，绝不跨列比绝对值）**

| metric | CC S2/B ratio [95% CI] | Codex CX-S2/CX-B ratio [95% CI] | 同号 | E1 阈值 |
|---|---|---|---|---|
| turns | 0.670 [0.579, 0.776] | **0.897 [0.820, 0.979]** | ✔ | ≤ 0.80 → 未达 |
| cost | 0.583 [0.514, 0.661] | **0.854 [0.765, 0.952]**（28 任务） | ✔ | ≤ 0.80 → 未达 |
| input tokens | 0.414 [0.329, 0.521] | **0.732 [0.597, 0.901]**（28 任务） | ✔ | ≤ 0.60 → 未达 |
| wall clock（探索性） | 0.657 [0.576, 0.749] | 0.919 [0.758, 1.064]（剔 H30） | 不显著 | — |

- 三个效率指标在两个 harness 上**同号**（skill 更省），这是本批最稳的跨 harness 观察；但幅度都明显更小，三项都达不到 E1 的预注册阈值。**E1 不在 Codex 上检验**（C4 只判 UCR 方向），这里列出阈值只为说明“方向一致 ≠ 幅度可比”，不能反过来当作 E1 在 Codex 上失败。
- 幅度不可跨 harness 比较，原因三条，都写进局限：
  1. **turns 语义不同**：Claude Code 用 `num_turns`（主循环请求数 + 1），Codex 是 runner 自己实现的近似计数（把 `agent_message`、`command_execution`、`file_change` 各算一轮，`max_turns` 也用同一计数截断；H30 的 4 + 38 = 42 就是算例），`runs/codex/CX_SMOKE.md` 已记录这一点；
  2. 重复次数不同：CC 是每任务 3 次取均值，Codex 每任务 1 次；
  3. harness 自身开销不同：同任务的 bare 单次成本 CC 0.127 CNY、Codex 0.166 CNY，输入 token CC 1.59 M、Codex 0.97 M——两者的成本结构不同（缓存命中率、工具往返），所以只能比“skill 相对 bare 的比值”。
- 触发率两个 harness 都是 1.00（CC S2 90/90，Codex CX-S2 30/30），这一点也一致。
- **一个与效率叙事不完全一致的描述性点**：在 Codex 上，首次写出可解析 `table.json` 的步序中位数是 bare 26、skill 28（`table_turn_exact`，事件计数），skill 并没有更早交表；这与第一轮“S2 有 81% 的运行在 15 轮内存表、bare 只有 37%”的方向相反。计数单位不同、也没有 trace 可查，因此这里只记录、不解释，也**不能**据此写“skill 让交表更慢”。

## 5. 失败类型（RUBRIC §5）

计数单位：运行数 / 该条件 30 个 run。F5 需要 J1 评审，本批未跑，故为 n/a。

| 条件 | F0 未触发 | F1 无效表（valid=0） | F2 行错误 | F3 MER > 0 | F4 ≥1 条非逐字引句 | F5 J1 判 no | F6 轮数用尽 | 无表（未交表） |
|---|---|---|---|---|---|---|---|---|
| CX-B | —（无 skill） | 4（H07、H17、H21、H27） | 0 | 0 | 15（42/947 条引句不逐字） | n/a | 1（H10，仍交表） | 0 |
| CX-S2 | 0（触发 30/30） | 1（H30） | 0 | 1（H30，MER=1） | 7（7/769 条引句不逐字） | n/a | 1（H10，仍交表） | 1（H30） |

逐条说明：

- **F1**：bare 的 4 个无效表全部落在 H07/H17/H21/H27——open 模式、请求缺 3–6 列约束。与第一轮 §6.2(b) 同一组任务、同一原因（本轮无法核对列数，因为逐 run 输出文件不在本地）。CX-S2 的唯一 F1 是 H30，但它其实是“完全没有产出”（`parse=none`），更接近“无表”而非“格式错”，两列同时计入只为与 rubric 的 `valid=0` 定义对齐。
- **F2**：`valid=1` 的 26 个 bare run 按 M0 的行数与 arXiv ID 集合校验，行层次必然匹配，故为 0；4 个 `valid=0` 的 bare run 无法在本地区分“行错误”与“列数超限”（第一轮对同一组任务的诊断是列数，7–17 列），此处按 0 记但保留这一不确定性。
- **F3**：CX-S2 的 MER 0.0333 全部来自 H30（按 rubric 无表记 MER = 1）；仅交表样本两条件 MER 都是 0。
- **F4**：bare 42/947（4.4%）条引句未逐字，15 个 run 至少一条；skill 7/769（0.9%），7 个 run。方向与第一轮一致（F4 计数 bare 62/90、S2 52/90），但本轮 skill 的失效率低得多，且这是“引句存在性”指标，与 UCR 的“是否支持”不同，不能当作质量结论。
- **F6**：两条件各有 1 个 `error_max_turns`（H10），**都交了表**，`turn_cap_no_table` 两条件都是 0.000。引用时必须用 `cap_no_table_rate`，不能拿 `error_max_turns` 计数说“轮数用尽未交表”。
- **无表**：只有 CX-S2 H30 一个，且是 `timeout` 而非正常结束（原因是模型流传输失败，见 §1；与 skill 脚本无关）。
- **H10 的两个 run**（`usage_complete=false`，tokens/cost 记 0）：bare H10 交表但 valid、UCR 0.0556（4 个负差任务之一）；skill H10 交表、UCR 0。它们对 UCR 全部有效，只对 tokens/cost 均值无效。

## 6. 反 hallucination 自查

**A. 复算一致性**：`summary.json → summary` 里的 `UCR_mean`、`MER_mean`、`delivery_rate`、`valid_rate`、`turns_mean`、`abstention_rate_mean` 全部由 `scores.jsonl` 逐 run 重算，结果逐位一致（UCR 0.015185/0.033333、MER 0.0/0.033333、delivery 1.0/0.96667、valid 0.86667/0.96667、turns 42.0667/38.0、弃答 0.00889/0.01583）。`cny_total` 4.9668 + 4.0726 = 9.0394 CNY，与 `C4_RAW_RESULTS.md` §5 的 `step_spent=9.039` 一致。

**B. 逐数字出处**

| 本文的数字 | 值 | 源文件 → 字段 |
|---|---|---|
| exp_id | `aa95f4a0-fc5e-4fc9-a027-bce08b9de54c` | `cx_ho/exp_id.txt`；`C4_RAW_RESULTS.md` §2 |
| 条件级汇总（delivery / valid / UCR / MER / turns / cost / tokens / 触发率 / skill_load） | §0 表 | `cx_ho/summary.json → summary.cx_bare`, `summary.cx_skill_v2` 同名键 |
| 逐 run 的 UCR / UCR_v1 / MER / delivered / valid / parse / turns / quotes / abstained / n_cells / turn_cap_no_table | §2、§3、§5 | `cx_ho/scores.jsonl` 同名字段 |
| 逐 run 的 status（ok / error_max_turns / timeout）、sec、cny、in_hit、in_miss、out | §2、§5 | `cx_ho/summary.json → rows[]` 的 `status`、`sec`、`cny`、`in_hit`、`in_miss`、`out` |
| ΔUCR、CI、Wilcoxon p、非零对数、几何均值比 | §0、§1、§3、§4 | `analysis/c4_stats.json`（`main`、`delivered_only`、`sensitivity.*`、`efficiency_*`），由 `analysis/scripts/analyze_c4.py` 从上述两个文件算出 |
| 25 个零差 / 4 负 / 1 正；逐任务 Δ（H10 −0.0556、H18 −0.100、H19 −0.250、H25 −0.050、H30 +1.000） | §2 表 | `c4_stats.json → per_task_delta_UCR`；原始值 `scores.jsonl` |
| 弃答单元格 4/511 与 7/510 | §0、§2 | `scores.jsonl → abstained, n_cells` 求和 |
| 引句 905/947、762/769、失效 run 15/7 | §0、§5 | `scores.jsonl → quotes, quotes_ok` 求和与逐 run 判断 |
| bootstrap 中“全零样本”占比 4.28%（28 任务）/ 1.48%（29 任务） | §3 | 用同一脚本同一种子重采样现算（`np.random.default_rng(20261126)`），非估计 |
| 工具调用构成（`file_change` 97/55、`command_execution` 1006/911、`agent_message` 159/174）；首次表步序中位 26/28（≤15 步 2/30、0/29） | §2 D12–D13、§4 | `index_cx_bare.jsonl` / `index_cx_skill_v2.jsonl → tool_calls, table_turn_exact`（逐 run 求和 / 取中位） |
| `key_hits_redacted` 60/60 全为 0 | §6 C、§7-8 | 两个 `index_cx_*.jsonl` 同名字段 |
| H30：`timeout`、`exit_code −15`、3955.0 s、42 轮、`usage_complete=false`、`scripts_run` 含 `arxiv_meta.py` ×2、无 `table.json` | §1、§2、§5 | `C4_RAW_RESULTS.md` §4（**逐 run 的 `run.json` 不在本机**，此项只有 Type-A 汇总作为来源）；`status=timeout` 与 `sec=3955.0` 可在 `summary.json → rows` 复核 |
| H30 trace 末四条（item_39/40 两条命令 exit 0、item_41 `agent_message`、末条 `error` = transport error）、无 `turn.completed`、`stderr.txt` 39 B | §1、§2、§5 | Venus `$A9_RUNS/cx_ho/cx_skill_v2/H30_r1/{trace.jsonl, stderr.txt}`（Leader 2026-11-27 读取；**该目录不在本机**，我未直接读取） |
| CC 的各列（0.922/0.989、0.117/0.013、0.048/0.002、36.0/23.4、0.127/0.071、0.670/0.583/0.414、任务内 SD 0.030） | §0、§4 | `analysis/FINDINGS.md` §0 主表、§4 E1 表、§6.2(b)（由 `analysis/stats.json` 支撑；本轮未重算 CC） |
| 独立裁决的模型、调用次数、token、余额 | §1 | `review-stage/result_to_claim_c4.json`（`model`、`usage`、`raw`）；余额 [private] 来自 `cx_driver.log` 末行，[private] 为 2026-11-27 一次 `/user/balance` 查询 |

**C. 本轮未能独立复核的项**（如实列出，不当作已核）：

1. 逐 run 的 `run.json` 与 `trace.jsonl` 本体不在本机。不过 `index_cx_bare.jsonl` / `index_cx_skill_v2.jsonl` 是同一 `run.json` 的字段投影，**逐 run 的 `exit_status`、`exit_code`、`usage_complete`、`scripts_run`、`tool_calls`、`table_turn_exact`、`output_files`、`key_hits_redacted` 已在索引层复核**（H30 各项与 `C4_RAW_RESULTS.md` §4 一致；`key_hits_redacted` 60/60 全为 0）。真正缺的是 `trace.jsonl`。
2. 60 个 run 目录的存在性（`find … | wc -l = 60`）：未复核（索引里有 30 + 30 条记录，可作为间接证据）。
3. H30 的归因：**已确证**，但证据由 Leader 读取（`trace.jsonl` 不在本机，我本人未直接读取）；文档按 Leader 提供的 trace 原文记录，未自行复核字节。
4. 三跳 sha256 一致性（MC5 → 会话 → Venus）：未复核。
5. Claude Code 各列：抄录第一轮结果，未重算。

**D. 文献引用**：本文只引用项目内文件（`CLAIMS.md`、`VALIDATION_PLAN.md`、`RUBRIC.md`、`FINDINGS.md`、harness 与 skill 源码），没有引入外部文献，不存在引用幻觉风险。

## 7. 这不能说明什么

1. **不能说明 skill 让 Codex 的表变差**。全运行口径的正号完全来自 H30 一次 3955 s 超时（无表 → UCR = 1），而该超时是模型 API 流的传输失败、与 skill 无关（§1）；把它当成质量信号会得出反事实结论。反过来，**也不能说明 skill 让 Codex 的表变好**——去掉它之后效应只剩 1.6 个百分点、4 个任务、p = 0.125。
2. **不能给出效应量**。1 rep/task、30 个任务、25 个任务零差；任务级 CI 的宽度（±0.06）远大于点估计（0.016）。
3. **不能说明 skill 加载 token 的成本**。`skill_load_tokens` 与 `skill_script_output_tokens` 两个条件全为 null（Codex harness 未计算，60/60 缺失）。本批所有成本结论都不含“读 SKILL.md + 跑脚本”的 token。**不得**用 Claude Code 的 1,376 tokens/run 代替。
4. **不能跨 harness 比 turns / 成本 / 耗时的绝对值或幅度**。turns 语义不同，重复次数不同，harness 开销不同（§4）；只能各自算比值、只看同号。
5. **不能说明 MER 上有差异**。MER 0 → 0.0333 全部来自 H30 一个无表 run；仅交表样本两条件都是 0。
6. **不能说明交付率差异是 skill 的作用**。1 : 0 的不一致对，精确 McNemar p = 1.0，方向还是 skill 少交一个（H30）。
7. **不能说明引句支持度（C6）、表级有用性（J2/J3）在 Codex 上如何**。Codex 批次只跑了第 1 层确定性评分，没有 J1/J2/J3。本文 F4 的“逐字率”不等于支持度。
8. **不能说明隔离充分**。Codex `-s workspace-write` 只限制写、不限制读：沙箱内可读密钥文件与 `eval/tasks/heldout/*.json`（含 `expected_aspects`），MC5 上没有 `*.gold.json` 因此没有 gold 泄漏。这是 D7 已接受的已知局限（缓解：密钥文件改名、trace 审计 `key_hits_redacted=0`、任务集固定非恶意），**不得写成“完全隔离”**。
9. **不能说明“Codex 比 Claude Code 强/弱”**。CX-B 的全运行 UCR（0.0152）低于 CC 的 B@60（0.117），但两者的差别同时包含 harness、1 次 vs 3 次重复、以及 CC 的无效表/未交表计入方式；本文不解释这个差。
10. **不能说明机制**（A9：效率来自现成脚本）。本轮只有事件计数层面的间接线索（`file_change` 3.23 → 1.83 次/run），没有 trace 派生统计，机制证据仍主要来自 Claude Code 批次。

## 8. 交付给 Parker 的数字清单

以下每格都写成“表格 → 数字 → 源字段”，可直接落到 `paper/sections/results.tex` 的 `tab:codex` 与 `results_tables.tex` 的 `tab:claims`。全部为中性数字，不含形容词。

### 8.1 `tab:codex` 逐格

| 表格位置 | 该填 | 源字段 |
|---|---|---|
| Codex bare / delivery | `1.000` | `summary.json → summary.cx_bare.delivery_rate` |
| Codex bare / UCR (all) | `0.015`（0.0152） | `summary.cx_bare.UCR_mean` |
| Codex bare / turns | `42.1`（42.07） | `summary.cx_bare.turns_mean` |
| Codex bare / cost per run | `0.168` | 28 个完整 usage 任务的 `rows[].cny` 均值（0.1683）；全 30 均值 0.1656 因 3 个 run 记 0 而偏低，不要用 |
| Codex bare / skill triggered | `--` | `summary.cx_bare.skill_trigger_rate = 0` |
| Codex skill v2 / delivery | `0.967` | `summary.cx_skill_v2.delivery_rate`（29/30） |
| Codex skill v2 / UCR (all) | `0.033`（0.0333） | `summary.cx_skill_v2.UCR_mean` |
| Codex skill v2 / turns | `38.0` | `summary.cx_skill_v2.turns_mean` |
| Codex skill v2 / cost per run | `0.146` | 同 28 任务口径（0.1455） |
| Codex skill v2 / skill triggered | `30/30` | `summary.cx_skill_v2.skill_trigger_rate = 1.0` |
| Δ·delivery | `$-$0.033 [$-0.100$, 0.000]` | `c4_stats.json → delivery` |
| Δ·UCR (all) | `+0.018 [$-0.030$, $+0.095$]` | `c4_stats.json → main.UCR` |
| ratio·turns | `0.897 [0.820, 0.979]` | `c4_stats.json → efficiency_all30.turns.geo_ratio` |
| ratio·cost | `0.854 [0.765, 0.952]` | `c4_stats.json → efficiency_usage_complete.cny` |
| ratio·skill triggered | `--` | 两条件 0 / 1.0，无可比比值 |

表格脚注建议（一句，中性）：`Cost is computed on the 28 tasks where both runs report complete usage; three runs record zero usage (bare H10, skill v2 H10, skill v2 H30), so means over all 30 tasks are biased downwards.`

若空间允许，另起一行给出可选的补充行（不进主表也行）：

| 补充行 | 该填 | 源字段 |
|---|---|---|
| UCR, delivered only | bare `0.016` → skill `0.000`，Δ `$-$0.016 [$-0.036$, $-0.002$]`（29 任务） | `summary.*.UCR_delivered_mean`；`c4_stats.json → delivered_only.UCR` |
| valid rate | `0.867` → `0.967`（Δ `+0.100 [$-0.033$, $+0.233$]`） | `summary.*.valid_rate` |
| input tokens | bare `0.98 M` → skill `0.70 M`，ratio `0.732 [0.597, 0.901]`（28 任务） | `c4_stats.json → efficiency_usage_complete.in_total` |

### 8.2 `tab:claims` 的 C4 行

| 列 | 该填 |
|---|---|
| criterion | `Codex: $\Delta$UCR(v2$-$B) CI upper bound $<0$`（保持原文，不改成两侧检验） |
| result | `$+0.018$ [$-0.030$, $+0.095$]; upper bound $>0$（符号由 1 个超时未交表 run 决定）` |
| verdict | `not supported` |

### 8.3 方向句（可直接放进 `results.tex` 的 C4 段，一句）

> On Codex the skill left no unsupported cells in the 29 tables it delivered, against 0.016 for bare, but over all 30 runs $\Delta$UCR was $+0.018$ [$-0.030$, $+0.095$], so the pre-registered criterion (CI upper bound below zero) was not met; the positive sign comes entirely from one run that timed out without saving a table.

短版（若版面紧张）：

> On Codex the pre-registered C4 direction was not met ($\Delta$UCR $+0.018$ [$-0.030$, $+0.095$]); the positive sign comes from one run that timed out without saving a table, and over delivered tables the difference is $-0.016$ [$-0.036$, $-0.002$].

### 8.4 局限句（替换 `limitations.tex` 里 “Codex: \todo{C4}”）

> Second agent: Codex CLI 0.172.0 with the same model, 60 turns and one run per task; the pre-registered C4 direction was not supported, and the within-harness efficiency ratios are reported as descriptive only, because the two harnesses count turns differently and one run failed at the harness level.

另需一句说明隔离（D7 已接受）：

> The Codex sandbox restricted writes but not reads, so the agent could read the API key file and the task files (no gold answers were present on that machine); the key never appeared in any of the 60 run directories, and the smoke-test traces showed no access outside the workspace (the 60 held-out traces were not re-audited for path access).

### 8.5 附录一句话（`appendix.tex` 的 harness 段之后）

> Codex batch: 60 runs (30 tasks $\times$ 2 conditions, 1 run per task), serial, off-peak; total usage cost 9.039 CNY. One skill-v2 run (H30) ended with a transport error on the model stream (`Reconnecting... stream disconnected before completion`), stalled without a further `turn.completed`, and was terminated by the harness at 3955 s; it saved no table and is scored as a no-table run under rubric v1.1.

### 8.6 明确不要写的话（避免过度声称）

- 不要写 “the skill improved sources on Codex” / “the effect replicated on a second harness”；
- 不要写 “the skill made Codex worse”（会把一次超时说成质量结论）；
- 不要写 “Codex turns/cost fell by X% relative to Claude Code”（跨 harness 不可比）；
- 不要写 “skill load is cheap on Codex”（`skill_load_tokens` 未测）；
- 不要把 `error_max_turns` 计数写成“轮数用尽未交表”（两条件 `cap_no_table_rate` 都是 0）；
- 不要把 H30 写成“skill 脚本联网阻塞/脚本超时”（trace 显示是模型流传输失败，脚本此前都已正常结束）；写 `transport error on the model stream` 即可。