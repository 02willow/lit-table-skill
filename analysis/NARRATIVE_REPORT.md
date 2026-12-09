# NARRATIVE_REPORT — `lit-table`: what a skill takes off the model's hands（round 1，rsi/v1）

- 读者：写作者（Parker）与组员，用于英文课程报告（≤ 6 页）与海报。作者：Felix，2026-11-26。
- 状态：**用户已审阅通过**（2026-11-26）。用户决定 C1 按预注册预案写作：C1 作为天花板负结果呈现，E1/E2 作为主正结果，J2 下降在局限中显式写出。各主张的判定抄录自独立跨模型裁决（`review-stage/result_to_claim.json`，`deepseek-v4-pro`）。
- 数字来源：`analysis/stats.json`（由 `analysis/scripts/analyze.py` 从 `runs/heldout/` 的 420 个 `run.json` 和评分文件算出）。逐条四段式分析见 `analysis/FINDINGS.md`。下文方括号内是“FINDINGS 节号 / stats.json 路径”。

## 1. 一句话主线（建议英文标题方向）
> On a real student task (multi-paper comparison tables with verbatim evidence), a small agent skill did **not** make DeepSeek's tables better-sourced when the agent had enough turns — it was already near the ceiling — but it made the agent **reach a delivered table with 33% fewer turns and 42% lower cost at the same budget**, moved the delivery-vs-budget curve left (100% vs 70% delivered at 30 turns), and raised LLM-judged strict evidence support; the same gains appear when the skill text is simply injected into the prompt, and the skill's "short value" rule cost some judged usefulness.

叙事框架沿用预注册的 VALIDATION_PLAN v1.1 §F：**“skill 把什么从模型手里拿走了”**，而不是“skill 提升了质量”。

## 2. 故事弧
1. **问题**：同学写 related work 时要做文献对比表，表格每格都应有可核对的出处。在同一份输出约定下（所有条件都要求逐字引句），一个 skill（流程 + `arxiv_meta.py` + `verify_table.py`）能帮多少？[CLAIMS §0–1]
2. **设计**：
   - 30 条 held-out 任务，来自 ArxivDIGESTables，与 skill 的开发集无关；
   - 条件：bare、v1、v2（基于 dev 失败分析修订）、v2 正文注入；
   - 同一模型（`deepseek-flash`）、同一 harness（Claude Code 2.1.332）、同一轮数上限；
   - 预注册了 C1 很可能因天花板而不成立，并新增 E1/E2/C6 [CLAIMS §8]。
3. **高潮（正结果）**：
   - 同预算下效率显著提升（E1）；
   - 紧预算下交付率显著提升（E2）；
   - 严格支持度提升（C6，LLM 评审）。
4. **转折（负结果，同样详写）**：
   - C1 按原阈值不成立：绝对降幅不足，J2 有用性下降；
   - C2 不成立：v2 对 v1 的修订没有通过预注册检验，Year 引句问题变差；
   - 注入与 skill 等价（C3c），说明价值在内容，不在按需加载机制。
5. **结尾**：“when not to use it”（§6），以及后续工作（人工校准、Codex、难集）。

## 3. 关键数字（可直接用于正文与海报；均为 30 任务配对，95% CI 为任务聚类 bootstrap）

| # | 说法 | 数字 | 来源 |
|---|---|---|---|
| K1 | bare 在 60 轮下已接近出处天花板 | 只看交表运行，UCR 0.048 [0.020, 0.086]，MER 0.005 | F§0 / `conditions/B@60/UCR_delivered` |
| K2 | 全运行 UCR 下降，但没到预注册阈值 | 0.117 → 0.013；Δ −0.104 [−0.176, −0.045]，p = 2.1e−4；阈值 −0.15 ✘ | F§2 / `C1/dUCR` |
| K3 | 不是靠乱贴引句（A3 被排除） | lenient SCR Δ +0.152 [0.095, 0.222] | F§2 / `C1/dSCR_lenient` |
| K4 | 有用性下降（越过非劣界） | J2 4.66 → 4.21，Δ −0.45 [−0.66, −0.18]；界 −0.3 ✘ | F§2 / `C1/dJ2_delivered` |
| K5 | 同预算下更省 | 几何均值比：轮数 0.67 [0.58, 0.78]，成本 0.58 [0.51, 0.66]，输入 token 0.41 [0.33, 0.52]；Holm p ≤ 1.4e−5 | F§4 / `E1/efficiency` |
| K6 | 绝对值 | 每次成本 0.127 → 0.071 CNY；轮数 36.0 → 23.4；耗时 63.6 → 40.0 s | F§0 |
| K7 | 预算曲线左移 | @30 交付 0.70 → 1.00，不一致对 9 : 0，精确 McNemar p = 0.0039；@15 交付 0.30 → 0.83 | F§5 / `E2` |
| K8 | 交付率 ≥ 90% 所需的最小轮数 | bare 60，skill 30 | `E2/min_T_delivery_ge_0.90` |
| K9 | 严格支持度（LLM；J1 已做 100 格人工复核，κ=0.384） | 0.564 → 0.764，Δ +0.200 [0.139, 0.268]，Holm p = 1.0e−6；长度标准化后差距约 0.09（探索性） | F§3 / `C6` |
| K10 | 内容与机制的区分 | INJ 与 S2 的 UCR 等价（Δ −0.007，TOST p = 8.1e−4）；INJ 成本再低约 14%（探索性） | F§6.1 / `C3` |
| K11 | 触发不是瓶颈（仅 1 个 skill） | 触发 150/150 | `C3/trigger` |
| K12 | eval 驱动修订没有通过检验 | v2 − v1 的 ΔUCR −0.022，p = 0.23；T1 −30%（目标 −50%）；T3 Year 引句判 no 由 6/18 变为 16/27 | F§6.0 / `C2` |
| K13 | 机制痕迹（trace 启发式） | 出现自写引句校验代码的运行：bare 62/90，v2 5/90，注入 0/60 | F§4 / `exploratory_A9_trace` |
| K14 | skill 加载成本 | 每次约 1,376 token（v2），约为 bare 输入 token 的 0.09% | `conditions/S2@60/skill_load_tok` |

写作提醒：
- K9、K4、K3 都来自与 agent 同族的 LLM 评审：K9（严格支持度）已做 100 格 J1 人工复核（κ=0.384，方向成立、量级未校准）；K4、K3（J2/J3）仍未经人工校准，正文必须标注这一点。
- K1–K2、K5–K8 是确定性指标或计数，可以作为主证据。

## 4. 建议图表
1. **Table 1（主表）**：用 FINDINGS §0 的四列表 B / S1 / S2 / INJ。行建议保留：delivery、valid、UCR（all 与 delivered）、MER、strict SCR、J2、turns、input tokens、cost、wall clock、trigger、skill-load tokens。
2. **Figure 1**：`analysis/figures/fig1_budget_curve.png`，三联图（交付率、全运行 UCR、成本），海报主图。
3. **Figure 2**：`analysis/figures/fig2_efficiency.png`，@60 下四个条件的轮数、输入 token、成本、耗时。
4. **Figure 3**：`analysis/figures/fig3_failure_types.png`，失败类型堆叠图（A9 要求的 failures by type）。
5. **Figure 4（可放附录或海报“when not to use it”角）**：`analysis/figures/fig4_per_task.png`，逐任务成本比和质量差。
6. 生成脚本：`analysis/scripts/make_figures.py`，只读取 `stats.json` 与 `tables/per_task.csv`。

## 5. 结果段落的写法建议（按主张组织）
- **C1（不成立，如实报告）**：写成“预注册预期成立”：bare 的出处率已在天花板附近，UCR 差主要来自 bare 未交表或交出无效表。同时报告 J2 下降，并给出可能原因：v2 把值压到约 7 词；J2 只看值、不看引句（探索性）。
- **E1 与 E2（主正结果）**：放在 C1 之后，作为“skill 真正改变了什么”的回答。附 trace 机制证据（K13）和 A10 交叉检验：轮数上限对模型不可见，@60 运行的事后截断伪曲线与实跑一致（F§5）。
- **C6**：作为“省轮数没有以出处变弱为代价”的证据（回应 A8）。同时写明长度混杂（约四成差距可由值更短解释）和评审未校准。
- **C3**：触发率 100%；注入等价。结论按 CLAIMS A2 改写为：“这份流程和脚本有效，skill 只是分发载体。”
- **C2（不成立）**：给出修订日志与 dev/held-out 对比。dev 上 v2 的严格 SCR 为 0.741（v1 0.477）；held-out 上为 0.764 对 0.649，方向一致但幅度缩小，T3 变差。这是课程题目要求的 eval-driven 修订的诚实评估。
- **C4**：写作“未测：Codex 运行机（MC5）本轮离线”，不能用别的模型充数。
- **E3**：未采纳难集，不出现在结果中，可放在未来工作。

## 6. When not to use it（报告节，证据见 FINDINGS §7）
1. 预算充足、全文已在本地、篇数 ≤ 5，并且只关心“每格有没有出处”时：bare 已经足够，只看交表运行的 UCR 为 0.048。
2. 指定列的简单任务：成本优势最小，几何成本比 0.63；open 任务为 0.54。H04、H30 上 skill 不省钱（分层为探索性）。
3. 需要信息密集的长单元格时：v2 的短值规则让 J2 与 J3 下降（LLM 评审）。
4. 年份等元数据列：v2 常引用不陈述年份的句子（16/27 判 no）。
5. 可以把指令常驻上下文时：注入版在 UCR 上等价，并且更省（探索性）。
6. 15 轮的极紧预算：skill 也只交付 83%。

## 7. 局限与有效性威胁（报告“Failures & Limitations”节）
**内部有效性**
- LLM 评审（J1/J2/J3、弃答抽检）与 agent 同为 DeepSeek 家族，且没有做 RUBRIC §3 要求的人工校准（40 张表、100 个单元格）。CLAIMS §4 第 2 条最低证据**尚未满足**，C6、SCR、J2 结论应标为“LLM 评审下”。
- 不同条件的批次按顺序运行，prompt 缓存状态不同，可能影响成本比较（B@15 的缓存未命中比例为 8.8%，B@60 为 3.5%）。
- Claude Code 的 `Agent` 子代理请求不计入 `--max-turns`（B@15 H12_r1 有 40 次主请求）。全部 420 次运行中只有 2 次使用，影响很小，但它是同预算设计的一个漏洞。
- `run.json` 与评分文件在 S2@15 H05 上有 1 处交付标记不一致：表已写出但无法解析，评分按未交表计。

**测量有效性**
- 4 个 open 任务（H07、H17、H21、H27）的请求没有写“3–6 列”，rubric 却按 3–6 列判 valid。bare 在这些任务上的 10 张无效表主要反映提示词缺陷，而不是出处能力。
- H29 的 “WSI” 缩写有歧义（实际指 wireless signal identification）。4 次运行（bare、v1、v2 都有）停下来向用户澄清，按 rubric 记为失败。
- J2/J3 只评了 B 与 S2；10 份评审回复缺少 J3。

- 敏感性（探索性）：剔除 H29 与 H07/H17/H21/H27 后，C1 ΔUCR −0.075 [−0.141, −0.024]，C6 +0.169，E1 成本比 0.64，E2 仍为 8:0（p = 0.0078）[F§6.3 / `analysis/sensitivity.json`]。

**统计**
- 主比较（B 对 S2 @60）每任务 3 次重复，满足 ≥ 3 的要求。
- S1 与 INJ 只有 2 次重复，@15/@30 只有 1 次，结论分别标为次要或描述性。
- 30 个任务在 α = 0.05 时约有 80% 功效检出 d_z ≈ 0.53 的效应。

**外部有效性**
- 一个模型、一个 harness（C4 未测）、一个 skill；只覆盖本地全文、3–5 篇论文的设定。
- 任务来自一个数据集，主要是 CS 和 EE 论文。

**研究者自由度**
- C6 长度分层、trace 启发式、按 open/specified 分层都是事后探索，只能用来提出假设。

## 8. 给写作者的措辞边界
- 可以写：“at the same 60-turn budget, the skill reduced turns by about a third and cost by about 40%”；“with 30 turns, all skill runs delivered a table versus 70% of bare runs”。
- 必须加限定：“LLM-judged (κ=0.384 vs human) strict support rose from 0.56 to 0.76”；人工复核只确认方向，不确认幅度。
- 不能写：“the skill improves table quality / usefulness”（J2 下降）；“the revision v1→v2 improved the skill”（C2 不成立）；“skills work across agents”（C4 未测）；任何“实测”类的硬件措辞（本课题不涉及）。
- 贡献分类：E1/E2 有机制证据（脚本替代自写校验器、先存表），属于机制性改进；C6 有长度混杂，只作为次要证据；没有任何结论只靠单一排行榜数值。

## 9. 建议的后续工作（供 Leader 决策，Felix 不推进）
1. 人工校准（部分已完成）：100 个单元格的 J1 标注已做——两位作者盲标，人-人 κ=0.936、人-模型 κ=0.384，方向成立、绝对量级未校准（`runs/human_calibration/`）；**仍缺**两位组员按 RUBRIC §3 对 40 张表的 J2/J3 校准，补上才能检验 J2 下降是不是评审偏好长单元格（A7）。
2. Codex 运行（C4），等 MC5 上线。
3. harness：禁用或计数 `Agent` 子代理。
4. skill v3 候选（只能用 dev 修订，然后在新的 held-out 上检验）：修 Year 列规则；放宽短值规则以缓解 J2 下降。
5. 已完成去掉 H29 及 4 个缺列数约束任务的敏感性分析（FINDINGS §6.3，探索性）：所有结论方向与显著性不变，C1 ΔUCR 收缩到 −0.075，成本比 0.64。建议放附录。

## 10. 审计线索
- 原始运行：`runs/heldout/<tag>/`，exp_id 见 FINDINGS §0。trace 在 Venus 上 Nova 的会话目录，只读。
- 本轮新增评审与 trace 派生数据：`analysis/data/`（含 SHA256SUMS）。成本 0.61 CNY，已记入 `runs/COST_LEDGER.md`。
- 统计与作图：`analysis/scripts/{analyze.py, make_figures.py}`；本轮新增数据的生成脚本：`j2j3_batch.py`、`trace_probe.py`、`cost_curve.py`、`r2c_judge.py`。
- 数字核对：`analysis/verify_numbers.log`（通用检索）与 `analysis/verify_key_numbers.log`（关键数字按字段路径核对，0 处不一致）。
- 独立裁决：`review-stage/result_to_claim.json`。
