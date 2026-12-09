# Codex（C4）held-out 原始结果 — `cx_bare` + `cx_skill_v2` 各 30 run（Type-A，Nova，2026-11-27）

本文件只记录执行事实与原始汇总数字，**不含"好/坏""是否支持 claim"的判断**（Type-B 由 Felix 的跨模型裁决处理）。
所有数字均可追溯到同目录的 `scores.jsonl`、`summary.json`、`cx_ho.score.log`、`cx_driver.log`。

## 1. 执行事实

| 项 | 值 | 来源 |
|---|---|---|
| 执行机 | MC5 `[machine ID omitted]`（macos/aarch64），target `[machine ID omitted]` | 平台机器列表 |
| 工作目录 | `~<workspace>/a9cx` | — |
| Codex 版本 | `codex-cli 0.172.0` | 60/60 `run.json` 的 `harness` 字段 |
| 模型 / 思考档 | `deepseek-flash` / `reasoning_effort=low` | 60/60 `run.json` 的 `model`、`thinking_mode` |
| 轮数上限 | `max_turns=60` | 60/60 `run.json` 的 `max_turns` |
| 并发 | 串行，单进程（驱动脚本逐 run 推进） | `cx_driver.log` 逐条 run 记录 |
| 驱动日志时间窗 | 起 `2026-11-26 12:57:12`，止 `2026-11-26 20:41:40`（UTC+8） | `cx_driver.log` 首/末行 |
| 驱动日志末行 | `[2026-11-26 20:41:40] ALL DONE balance=[private] step_spent=9.039` | `cx_driver.log` |
| run 级时间窗 `cx_skill_v2` | `2026-11-26 12:57:13` → `19:17:24`（UTC+8） | run.json `start` 最小值 / `end` 最大值 |
| run 级时间窗 `cx_bare` | `2026-11-26 19:17:55` → `20:41:18`（UTC+8） | 同上 |

驱动日志内两处等待，均非 run 内部耗时：

- `14:01:15` – `18:06:34` 每 15 分钟一条 `peak hour, sleeping 15 min`（避开高峰计价），`cx_ho_s2` 的 H28–H30 因此顺延到 18:06 之后。
- `18:11:28` 起 H30 单跑 `3955 s`，至 `19:17:24` 结束（见第 4 节）。
- `cx_ho_s2` 的 H01–H11 期间驱动日志 `balance=` 为空（余额探测脚本此时未修好），H12 起才有余额值。

## 2. 回收与落位校验

| 项 | 结果 |
|---|---|
| `cx_ho_b.tar.gz` | 1,912,761 B，sha256 `002c80147f030aeaa1414ddf90aa80f588d2962b45ce174a2e8bef20f983c5f2` |
| `cx_ho_s2.tar.gz` | 1,813,937 B，sha256 `9e3ece575700173d3cc147cdaae232e18d4692f433ed98b590f22aab25744945` |
| 三跳一致性 | MC5 打包值 = 本会话工作区接收值 = Venus 上传值，两个包三处 sha256 全部一致 |
| Venus 落位 | `$A9_RUNS/cx_ho/{cx_bare,cx_skill_v2}` + `index_cx_bare.jsonl`（30 行）+ `index_cx_skill_v2.jsonl`（30 行）+ `balance_cx_bare.log` + `balance_cx_skill_v2.log` |
| run.json 计数 | `find $A9_RUNS/cx_ho -name run.json \| wc -l` = **60**（`cx_bare` 30、`cx_skill_v2` 30） |
| 交付文件 | `cx_bare` 30/30 有 `work/output/table.json`；`cx_skill_v2` 29/30（H30 无） |
| 评分命令 | `cd <repo>/harness && python report_batch.py --tag cx_ho --name "a9-lit-table cx_ho (Codex held-out: cx_bare + cx_skill_v2)"` |
| 评分退出码 | 0 |
| exp_id | `aa95f4a0-fc5e-4fc9-a027-bce08b9de54c` |
| 看板上报 | `待办：无`；曲线 MER 60 点、UCR 60 点、cost_cny 60 点；状态 done |
| 未触碰 | 未改动 `ho_*` 任何已有批次；未发起任何新的 agent 运行；`paper/`、`poster/`、`release/`、`skill/`、`harness/` 未改动 |

## 3. 每 condition 原始汇总（N=30 每格）

| 指标 | `cx_bare` | `cx_skill_v2` | 来源字段 |
|---|---|---|---|
| 运行数 n | 30 | 30 | `summary.n` |
| 交付率 delivery_rate | 1.000 | 0.9667 | `summary.delivery_rate` |
| 轮数用尽未交表率 cap_no_table_rate | 0.000 | 0.000 | `summary.cap_no_table_rate` |
| valid 率 | 0.8667 | 0.9667 | `summary.valid_rate` |
| UCR（全运行，rubric v1.1） | 0.0152 | 0.0333 | `summary.UCR_mean` |
| UCR（仅交表，n=30 / 29） | 0.0152 | 0.0000 | `summary.UCR_delivered_mean` |
| UCR（旧口径 v1） | 0.0233 | 0.0492 | `summary.UCR_v1_mean` |
| MER（全运行） | 0.0000 | 0.0333 | `summary.MER_mean` |
| MER（仅交表） | 0.0000 | 0.0000 | `summary.MER_delivered_mean` |
| 弃答率 abstention_rate | 0.0089 | 0.0159 | `summary.abstention_rate_mean` |
| 平均轮数 | 42.07 | 38.00 | `summary.turns_mean` |
| 平均耗时（墙钟） | 146.3 s（中位 120.2） | 248.7 s（中位 121.3；剔除 H30 后均值 120.9 s） | `summary.sec_mean`，分位/中位由 `summary.rows[].sec` 现算 |
| 平均输入 tokens | 972,354 | 649,846 | `summary.in_tokens_mean`（= `in_hit`+`in_miss` 逐 run 平均） |
| 平均输出 tokens | 25,137 | 19,390 | `summary.out_tokens_mean` |
| 每次成本（CNY） | 0.1656 | 0.1358 | `summary.cny_mean` |
| 批次成本（CNY） | 4.9668 | 4.0726 | `summary.cny_total` |
| skill 触发率 | 0.000 | 1.000 | `summary.skill_trigger_rate` |
| skill_load_tokens | null | null | `summary.skill_load_tokens_mean`（字段缺失，见 6.1） |
| exp_id | `aa95f4a0-fc5e-4fc9-a027-bce08b9de54c` | 同左（两 condition 同一批次上报） | `exp_id.txt` |

补充原始计数（`summary.rows`）：引用命中 `quotes_ok/quotes` 合计 `cx_bare` 905/947、`cx_skill_v2` 762/769；弃答率 >0 的 run `cx_bare` 2 个、`cx_skill_v2` 3 个。

### 3.1 非 ok 与无效 run 明细

| run | exit_status | 交表 | cap_no_table | 轮数 | 耗时 s | valid | UCR | MER | cost_cny |
|---|---|---|---|---|---|---|---|---|---|
| `cx_ho_b__cx_bare__H10__r1` | error_max_turns | 是 | 0 | 60 | 127.2 | 1 | 0.056 | 0.000 | 0.0 |
| `cx_ho_s2__cx_skill_v2__H10__r1` | error_max_turns | 是 | 0 | 60 | 180.4 | 1 | 0.000 | 0.000 | 0.0 |
| `cx_ho_s2__cx_skill_v2__H30__r1` | timeout | 否 | 0 | 42 | 3955.0 | 0 | 1.000 | 1.000 | 0.0 |

valid=0 的 run 共 5 个：`cx_bare` H07、H17、H21、H27（4 个，均正常交表 `parse=json`，UCR=MER=0.000）与 `cx_skill_v2` H30（未交表）。

## 4. H30 超时单列（`cx_ho_s2__cx_skill_v2__H30__r1`）

`run.json` 原值：

- `exit_status: "timeout"`、`exit_code: -15`（SIGTERM），`wall_clock_s: 3955.0`
- `delivered: false`，`output_files: {}`，`table_turn_exact: null`，`turn_cap_no_table: false`
- `num_turns: 42`，`usage_complete: false`，`input_tokens_cache_hit/miss = 0/0`、`output_tokens: 0`、`cost_cny: 0.0`
- `skill_triggered: true`，`scripts_run: ["scripts/arxiv_meta.py","scripts/arxiv_meta.py","scripts/verify_table.py"]`
- 驱动日志：`[2026-11-26 18:11:28] cx_ho_s2 H30 balance=[private] step_spent=4.073`，之后 66 分钟无新 run 记录，直至 `19:17:53 TAG cx_ho_s2 done`
- 评分侧：`parse=none`、`valid=0`、`UCR=1.000`（v1 亦 1.000）、`MER=1.000`、`quotes 0/0`，按 rubric v1.1 的 "no-table run counts UCR=1 and MER=1" 计入 `*_mean`

处理方式：**未重跑**，按 `NO_TABLE` 如实计入。因此 `cx_skill_v2` 的 `UCR_mean` 0.0333 = 1/30 全部来自 H30；其 `UCR_delivered_mean` 为 0.0000。

## 5. 成本

| 项 | 值 | 来源 |
|---|---|---|
| 本步花费（usage 合计） | **9.039 CNY**（精确 9.0394 = 4.9668 + 4.0726） | 60 个 `run.json` 的 `cost_cny` 求和；与 `cx_driver.log` `step_spent=9.039` 一致 |
| DeepSeek 余额（收尾） | **[private] CNY** | `cx_driver.log` 20:41:40 `ALL DONE` 行 |
| 项目累计花费 | **51.71 CNY**（基线 [private] → [private]） | `ledger_rows.md` 末两行 |
| 台账余额差（本步开工检查 → 收尾） | [private] → [private] = **10.28 CNY** | `ledger_rows.md`（10:32:00 与 20:41:40 两行） |

余额差 10.28 CNY 与 run.json 合计 9.0394 CNY **不可逐分对齐**，已核对到的部分：同步骤内 `cx_smoke` 两次 0.4542 CNY（12:00:30–12:06:44）、若干余额探测；差额残差 **0.786 CNY 未分解**，如实记录不推测（另见 6.3、6.4）。
台账关键行已追加至 `runs/COST_LEDGER.md` 的 "Notes Codex held-out step (Nova, 2026-11-26/27)" 小节。

## 6. 与预期不符 / 需下游注意的点

**6.1 `skill_load_tokens` 与 `skill_script_output_tokens` 全部缺失。** 60/60 `run.json` 均无这两个字段（`skill_triggered` 有的），因此 `summary.skill_load_tokens_mean` 与 `summary.skill_script_tokens_mean` 两个 condition 均为 `null`。这是本批汇总里唯一为 null 的指标，`scores.jsonl` 对应列亦为 null。原因未查证（不在本步职责内），仅记录。

**6.2 3 个 run `usage_complete=false`，其 tokens 与 cost 记为 0。** 即 `cx_bare` H10、`cx_skill_v2` H10、`cx_skill_v2` H30。它们的 `in/out tokens` 与 `cost_cny` 都是 0，故 `cx_bare`/`cx_skill_v2` 的 `in_tokens_mean`、`out_tokens_mean`、`cny_mean` 分母含这 3 个 0 值，均值被拉低；`cny_total` 也因此不含这 3 个 run 的真实消耗。

**6.3 H30 之后有一段无 run 的余额下降。** 平衡记录从 `18:11:28` 的 [private] 到 `19:17:53` 的 [private]，下降 0.34 CNY，其间无任何 run 记录。是否即 H30 的延迟结算，本步未验证，仅记录现象。

**6.4 每个 condition 各有 1 个 `error_max_turns`（H10），但都交了表。** 因此 `cap_no_table_rate` 两 condition 均为 0.000——"轮数用尽"与"轮数用尽且未交表"在本批不是同一件事，引用时请用 `cap_no_table_rate` 而非 `error_max_turns` 计数。

**6.5 `cx_ho_s2` 的 H01–H11 缺余额记录。** 驱动日志该区间 `balance=` 为空，`ledger_rows.md` 因此只有 `13:22:56` 起的逐 run 余额；这不影响评分，只影响成本按 run 的分摊精度。

## 7. 溯源清单

| 文件 | 内容 | 位置 |
|---|---|---|
| `scores.jsonl` | 60 行逐 run 评分（`run_id`/`condition`/`valid`/`UCR`/`UCR_v1`/`MER`/`abstention_rate`/`quotes_ok`…） | 本目录；源端 `$A9_RUNS/cx_ho/scores.jsonl`（Venus） |
| `summary.json` | `rows`（60 行，含 `status`/`turns`/`in_hit`/`in_miss`/`out`/`cny`/`sec`/`skill`）+ `summary`（两 condition 汇总） | 本目录 |
| `exp_id.txt` | `aa95f4a0-fc5e-4fc9-a027-bce08b9de54c` | 本目录 |
| `index_cx_bare.jsonl` / `index_cx_skill_v2.jsonl` | 两批各 30 行索引（原名均 `index.jsonl`，合批时改名保留） | 本目录 |
| `cx_ho.score.log` | 评分全程输出（60 行逐 run 明细 + summary + exp_sdk 上报汇总） | 本目录 |
| `cx_driver.log` | MC5 驱动日志 83 行，含逐 run 时间戳与 `ALL DONE` 行 | 本目录（源端 MC5 `$N/cx_driver.log`） |
| `ledger_rows.md` | 58 行余额台账（含 `13:22:56` 起逐 run 余额） | MC5 `$N/ledger_rows.md`；摘要见 `runs/COST_LEDGER.md` |

Venus 端保留：`$A9_RUNS/cx_ho/`（60 个 run 目录 + 上述评分产物 + 两个 `balance_*.log`），`$A9_RUNS/cx_ho.score.log`。
## 8. C6 严格支持度（2026-11-27 追加，Nova）

与主实验同脚本同口径：`eval/scorer/strict_scr.py --runs $A9_RUNS/cx_ho_b $A9_RUNS/cx_ho_s2`，J1 对每个 `quote_ok` 单元格评审。

| 条件 | 运行数 | 判定单元格 | strict SCR | lenient SCR | yes | partial | no | unparsed |
|---|---|---|---|---|---|---|---|---|
| `cx_bare` | 30 | 499 | 0.6409 | 0.7945 | 321 | 160 | 18 | 0 |
| `cx_skill_v2` | 30 | 488 | 0.7653 | 0.8402 | 389 | 78 | 21 | 0 |
| 合计 | 60 | 987 | — | — | 710 | 238 | 39 | 0 |

- 成本 0.2348 CNY（执行时段为高峰，单价×2 已计入）。
- 未交表的 `cx_skill_v2` H30 按脚本口径 strict SCR 记 0（无单元格可评）。
- 产物：`runs/codex/cx_strict_scr.jsonl`（逐单元格原始回复）、`runs/codex/cx_strict_scr.summary.json`（含 `per_run`）。
- 密钥缓解（D7）：真密钥移至 `~/.a9proxy.env`（600），`~/.deepseek_env` 已删除；运行器用 `HOME` 垫片取密钥，harness 未改。60 个 run 目录 322 个文件独立扫描，密钥命中 0。
