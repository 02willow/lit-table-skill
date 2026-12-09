# HELDOUT_RESULTS — held-out 主实验原始结果（round 1，rsi/v1）

- 执行：Nova，2026-11-26 02:48–04:44（UTC+8），Venus `[machine ID omitted]`；依据 VALIDATION_PLAN「修订 v1.1」§A/§D、ROUTE_PLAN D5/D6、`harness/run_heldout.sh`
- 本文件只给原始汇总与执行事实（Type-A），**不含结论性分析**；显著性检验、主张判定交 Felix
- harness：Claude Code 2.1.332 + `deepseek-flash`，非 thinking（421 次全部一致）；所有运行 `peak=false`（非高峰）
- 代码：git `e5abaa0` 的干净副本（`git archive`），harness / skill / eval 代码未改；v1 `65b771e95a12ab50`、v2 `85c82adfe84ef339` 冻结校验 OK，泄漏检查 PASS（每批前 `run_heldout.sh check` 都重跑）
- 同任务同条件（inject 除外）提示词 sha256 相同；inject 按设计前置 SKILL.md 正文

## 1. 数据（D5 + 合并）
- 1911.11966（H13）按 D5 改抓 v1：5 页，3,424 词，pdf sha256 `7e560eb9…f814`，txt sha256 `c4b6d842…408f`；`data/MANIFEST.json` 中该条带 `version: v1`、`withdrawn: true`、`withdrawn_note`（引 arXiv 撤稿说明与 D5 理由）。日志 `data/fetch_logs/heldout_fetch_round3_1911.11966v1.log`
- `merge_data.py --src <Nova a9h/repo/data> --src <Cole a9/repo/data>` → `merged 148 | needed 148 | missing 0 | problems []`，exit 0。合并目录 = `A9_DATA`，只读（`chmod a-w`），148 篇文本逐个按 MANIFEST sha256 复核通过；`run_heldout.sh check` 每批前再校 116 篇 held-out：`missing/bad []`
- `data/MANIFEST.json` 已替换为合并清单（148 条：dev 32 + held-out 116；旧 147 条内容不变，只多 `merged_from` 字段）

## 2. 各条件原始汇总（tier-1 打分 `report_batch.py`，rubric v1.1）
UCR 越低越好；“UCR（全运行）”把未交表的运行计为 1；“仅交表”只算存了 `table.json` 的运行。平均轮数为 Claude Code `num_turns`（= 主循环请求数 + 1，所以 @15 条件均值可能略高于 15）。成本为代理按 DeepSeek 价格算的用量估计。

| 代号 | tag | 运行数 | 交付率 | 轮数用尽未交表率 | valid 率 | UCR（全运行） | UCR（仅交表） | MER | 弃答率 | 平均轮数 | 平均耗时 s | 平均输入 tokens | 平均输出 tokens | 每次成本 CNY | 批次成本 CNY | skill 触发率 | skill_load_tokens 均值 | exp_id |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B@60 | `ho_bare_t60` | 90 | 0.922 | 0.078 | 0.800 | 0.117 | 0.042 | 0.083 | 0.008 | 36.0 | 64 | 1585523 | 10094 | 0.1266 | 11.396 | 0.00 | 0 | `4584d9bd-89bc-4101-aa12-82a0e7d510c9` |
| S2@60 | `ho_skill_v2_t60` | 90 | 0.989 | 0.000 | 0.989 | 0.013 | 0.002 | 0.008 | 0.024 | 23.4 | 40 | 604120 | 6103 | 0.0710 | 6.392 | 1.00 | 1376 | `ebddf847-ed99-4871-8269-6b839557195c` |
| S1@60 | `ho_skill_v1_t60` | 60 | 0.967 | 0.017 | 0.933 | 0.035 | 0.002 | 0.033 | 0.058 | 21.2 | 32 | 497050 | 4964 | 0.0616 | 3.696 | 1.00 | 1090 | `10005bc4-dfa0-4cef-b041-6978db13bf4d` |
| INJ@60 | `ho_inject_t60` | 60 | 1.000 | 0.000 | 0.983 | 0.006 | 0.006 | 0.003 | 0.038 | 20.4 | 33 | 510720 | 5155 | 0.0608 | 3.651 | 0.00 | 174 | `3bb7f5d0-f997-46db-823e-af1a858523c3` |
| B@30 | `ho_bare_t30` | 30 | 0.700 | 0.267 | 0.567 | 0.341 | 0.059 | 0.303 | 0.015 | 25.0 | 47 | 903938 | 7280 | 0.0910 | 2.731 | 0.00 | 0 | `3f72eff8-3ca7-4c42-949c-5faf4c4d742e` |
| S2@30 | `ho_skill_v2_t30` | 30 | 1.000 | 0.000 | 0.967 | 0.003 | 0.003 | 0.000 | 0.010 | 22.7 | 39 | 578020 | 5907 | 0.0717 | 2.150 | 1.00 | 1428 | `c351483a-1486-4551-a5fe-c809f1d9b08c` |
| B@15 | `ho_bare_t15` | 30 | 0.300 | 0.667 | 0.267 | 0.727 | 0.090 | 0.703 | 0.003 | 15.8 | 43 | 657213 | 5560 | 0.0921 | 2.764 | 0.00 | 0 | `9a31f83d-b295-42d4-a712-460a17f98282` |
| S2@15 | `ho_skill_v2_t15` | 30 | 0.833 | 0.133 | 0.833 | 0.178 | 0.013 | 0.167 | 0.020 | 15.4 | 28 | 348791 | 4065 | 0.0539 | 1.616 | 1.00 | 1460 | `7d11e072-248a-4fd7-82b7-378f66e85ac1` |
| pilot H30 B@60 | `ho_pilot_H30_bare_t60` | 1 | 1.000 | 0.000 | 1.000 | 0.000 | 0.000 | 0.000 | 0.000 | 39.0 | 80 | 1317254 | 15943 | 0.1320 | 0.132 | 0.00 | 0 | `63946160-c0d4-4688-9d6f-53a5192ca2d6` |

**C6 严格支持度（`strict_scr.py`，J1 对 B@60 与 S2@60 每个 `quote_ok` 单元格评审）**：2,863/2,863 个单元格已评，0 个未解析，成本 0.33 CNY。

| 条件 | 运行数 | strict SCR 均值 | lenient SCR 均值 | yes | partial | no |
|---|---|---|---|---|---|---|
| bare @60 | 90 | 0.564 | 0.698 | 842 | 418 | 81 |
| skill_v2 @60 | 90 | 0.764 | 0.850 | 1178 | 274 | 70 |

按 `strict_scr.py` 的口径，未交表运行的 SCR 记为 0，并计入均值（逐运行值见 `heldout/ho_strict_scr.summary.json` 的 `per_run`）。

## 3. 每批 exp_id（实验看板）
| tag | exp_id |
|---|---|
| ho_pilot_H30_bare_t60 | `63946160-c0d4-4688-9d6f-53a5192ca2d6` |
| ho_bare_t60 | `4584d9bd-89bc-4101-aa12-82a0e7d510c9` |
| ho_skill_v2_t60 | `ebddf847-ed99-4871-8269-6b839557195c` |
| ho_bare_t30 | `3f72eff8-3ca7-4c42-949c-5faf4c4d742e` |
| ho_skill_v2_t30 | `c351483a-1486-4551-a5fe-c809f1d9b08c` |
| ho_skill_v1_t60 | `10005bc4-dfa0-4cef-b041-6978db13bf4d` |
| ho_inject_t60 | `3bb7f5d0-f997-46db-823e-af1a858523c3` |
| ho_bare_t15 | `9a31f83d-b295-42d4-a712-460a17f98282` |
| ho_skill_v2_t15 | `7d11e072-248a-4fd7-82b7-378f66e85ac1` |

C6 严格判定由 `strict_scr.py` 输出到文件，没有上报看板（脚本本身不接 exp_sdk）。

## 4. 成本（DeepSeek 余额，`runs/COST_LEDGER.md` 每批前后各一行）
| 时点 | 余额 CNY |
|---|---|
| 本步开始（02:53 check） | [private] |
| 受保护批次（B@60 + S2@60）后 | 107.38 |
| 全部批次 + C6 后（04:41） | 90.32 |
| 结算复查（04:43） | 89.50 |

- 本步实际花费（余额差）：[private] − [private] = **34.86 CNY**，在 60 CNY 上限内；没有触及停线 64.36 和 50.01。项目累计花费 [private] − [private] = 40.51 CNY
- 用量估计合计：agent 运行 421 次共 34.53 CNY，C6 共 0.33 CNY，合计 34.86 CNY；与余额差一致（余额结算有几分钟延迟）
- 单次运行成本最高：B@60 0.347 CNY；所有运行都低于 1.00 CNY 的单次上限，没有运行被代理拒绝
- H30 试跑（最大任务，bare@60）：0.132 CNY，39 轮，已交表，远低于上限，所以按计划进入全量

## 5. 与计划的偏离
- **没有裁减**：§A 中 Claude Code 的条件全部按计划次数跑完（B@60 ×3、S2@60 ×3、S1@60 ×2、INJ@60 ×2、B/S2 @30 ×1、B/S2 @15 ×1，都是独立运行），并完成 C6；§D 的裁减顺序没有用上。Codex（CX-B / CX-S2）不在本步，因为 MC5 离线
- 执行顺序与 `run_heldout.sh main`/`e2` 不同：B@60 → S2@60 → C6 → B@30 → S2@30 → S1@60 → INJ@60 → B@15 → S2@15。这样排是为了在预算出问题时，受保护的批次和 E2 主检验点能先完成。各批互相独立，顺序不影响结果
- 我没有直接调用 `run_heldout.sh <phase>`，而是写了一个驱动 `runs/heldout/nova_driver.sh`：每批前跑 `run_heldout.sh check` 和余额守卫，然后用与 `run_heldout.sh run()` 相同的参数调用 `run_condition.py`（`--split heldout --tasks all --unlock-heldout`，batch cap 与脚本一致，`--jobs 4`），最后调用 `report_batch.py`。tag 命名也与脚本一致（`ho_<cond>_t<T>`）
- **额外的隔离层**：所有运行都放在外层 mount namespace 里（原样复用 harness 的 `isolate.py` 当包装器）。这一层屏蔽了 Cole 在 Venus 上的 `a9/repo`、`a9/runs`、`a9.tgz`，以及我抓取时的副本 `a9h`。原因是 harness 只屏蔽自身所在的仓库，而同一台机器上还有 Cole 那份仓库，里面也有 gold。屏蔽后，我在 `/usr/local/app /tmp /home /root` 范围内搜过，除被内层屏蔽的本仓库外没有任何 `*.gold.json`。这一层不改变 agent 看到的工作目录、提示词和网络
- 我没有看 `eval/gold/` 的内容；打分由 `score.py` 读取 gold 完成

## 6. 失败与异常运行清单（421 次）
- exit / 超时：没有 timeout，没有代理拒绝，`key_hits_redacted` 全部为 0。exit_status 只有 `ok` 和 `error_max_turns` 两种
- **未交表**（未存 `table.json`；计入 UCR=1、MER=1）：

| tag | 次数 | 运行 |
|---|---|---|
| ho_bare_t60 | 7/90 | H01_r1, H01_r3, H03_r3, H21_r1, H21_r2, H22_r1, H29_r3（全部为轮数用尽） |
| ho_skill_v2_t60 | 1/90 | H29_r1（正常结束，只存了 `table.md`） |
| ho_skill_v1_t60 | 2/60 | H17_r1（轮数用尽）, H29_r2（正常结束，只存了 `meta.json`） |
| ho_inject_t60 | 0/60 | — |
| ho_bare_t30 | 9/30 | H01, H03, H10, H11, H18, H19, H23, H24（轮数用尽）, H29（正常结束、未交表） |
| ho_skill_v2_t30 | 0/30 | — |
| ho_bare_t15 | 21/30 | 20 次轮数用尽 + H29（正常结束、未交表） |
| ho_skill_v2_t15 | 4/30 | H01, H06, H16, H22（轮数用尽） |

- 4 次“正常结束但没交表”都发生在 H29（bare@15、bare@30、v1@60 r2、v2@60 r1），可能与任务本身有关，留给 Felix 看 trace
- **交表但 valid=0**（共 20 次）：B@60 有 11 次（H07×3、H17×3、H27×3、H21_r3、H29_r1），B@30 有 4 次，B@15 有 1 次，S1@60 有 2 次（H21_r2、H27_r1），S2@30 有 1 次（H27_r1），INJ@60 有 1 次（H30_r2）。完整清单在各 tag 的 `scores.jsonl`（`delivered=1, valid=0`）。其中 `ho_bare_t60__bare__H29__r1` 的表有 0 条引文，C6 里没有可评的单元格
- 有 3 次 B@60 是“轮数用尽，但之前已存表”（error_max_turns 且已交表），按交表计
- 正常（非失败）但值得注意：B@15 每次平均成本（0.092）略高于 B@30（0.091）。这是原始观察，没有做解释

## 7. 文件位置
- git（小文件）：`runs/heldout/<tag>/{scores.jsonl,summary.json,index.jsonl,exp_id.txt}`、每次运行的 `run.json`（421 个）、`runs/heldout/ho_strict_scr.{jsonl,summary.json,log}`、批次日志 `*.log`、`driver.log`、`nova_driver.sh`、`leak_check_pre_heldout.txt`；`runs/COST_LEDGER.md`；`data/MANIFEST.json`
- 不进 git（trace、api.jsonl、work 目录，共 140 MB）：Venus `<workspace>/a9run/runs/<tag>/<cond>/<task>_r<rep>/`；合并数据 `…/a9run/data_merged/`（只读）
- 复跑、复评分：`a9run/masked.sh '<cmd>'`（内含 `env.sh`：A9_TOOLS = Cole 的 tools、A9_RUNS = 上面的 runs、A9_DATA = data_merged）

## Codex（C4）
- 机器 MC5 `[machine ID omitted]`；Codex 0.172.0（Cole 会话目录内的 npm 安装，用户全局 0.149.1 与 `~/.codex` 未动）；`deepseek-flash`，`reasoning_effort=low`（Codex 无"关闭思考"档），`max_turns=60`；串行单进程；只跑非高峰时段（14:01–18:06 等待高峰过去）
- 60 次运行全部完成：CX-S2（Codex + skill v2）30 次、CX-B（Codex bare）30 次，各 1 次重复，按计划
- 驱动：`runs/codex/cx_ho/cx_driver.log`（83 行，逐 run 时间戳 + 余额）；驱动脚本 `runs/codex/nova_cx_driver.sh`（本次实际执行的脚本，调 Cole 的 `run_codex.py` 原样，未改 harness）

### 汇总（每格 N=30，tier-1 rubric v1.1）
| 指标 | CX-B（Codex bare） | CX-S2（Codex + skill v2） |
|---|---|---|
| 交付率 | 1.000（30/30） | 0.967（29/30） |
| 轮数用尽未交表 | 0.000 | 0.000 |
| valid 率 | 0.867 | 0.967 |
| UCR（全运行） | 0.0152 | 0.0333 |
| UCR（仅交表） | 0.0152（n=30） | 0.0000（n=29） |
| MER（全运行） | 0.0000 | 0.0333 |
| 弃答率 | 0.0089 | 0.0159 |
| **C6 严格支持度**（strict SCR，yes 计 1） | **0.641** | **0.765** |
| C6 宽松支持度（lenient SCR） | 0.794 | 0.840 |
| C6 判定单元格 yes/partial/no | 321 / 160 / 18 | 389 / 78 / 21 |
| 平均轮数 | 42.07 | 38.00 |
| 平均墙钟（s） | 146.3 | 248.7（剔除 H30 后 120.9） |
| 平均输入 tokens / 输出 tokens | 972,354 / 25,137 | 649,846 / 19,390 |
| 单次成本（CNY，均值） | 0.1656 | 0.1358 |
| 批次成本（CNY，usage 合计） | 4.9668 | 4.0726 |
| skill 触发率 | 0.000 | 1.000（30/30 读到 `.agents/skills/lit-table/SKILL.md`） |
| exp_id（看板） | `aa95f4a0-fc5e-4fc9-a027-bce08b9de54c`（与 CX-S2 同批上报） | 同左 |

- C6 严格判定：与主实验同脚本同口径（`eval/scorer/strict_scr.py`，J1 对每个 `quote_ok` 单元格评审），987/987 个单元格判完、0 个未解析，成本 0.2348 CNY。结果 `runs/codex/cx_strict_scr.{jsonl,summary.json}`。未交表的 CX-S2 H30 按该脚本口径 SCR 记 0
- 逐 run 评分与运行记录：`runs/codex/cx_ho/{scores.jsonl,summary.json,index_cx_bare.jsonl,index_cx_skill_v2.jsonl,exp_id.txt,cx_ho.score.log}`；完整原始表与溯源见 `runs/codex/C4_RAW_RESULTS.md`
- 试跑（D01，bare + skill_v2 各 1 次）：0.454 元，exp `ac29659b-a299-4aee-8f48-841d559ced1d`，见 `runs/codex/CX_SMOKE.md`

### 成本
| 项 | 值 |
|---|---|
| 本步用量合计（60 run，按 `cost_cny` 求和） | 9.0394 CNY（CX-S2 4.0726 + CX-B 4.9668） |
| 试跑 | 0.4542 CNY |
| C6 严格判定 | 0.2348 CNY（在 10:45 前后执行，评审单价按当时时段×2 计，已计入上方数字） |
| 本步合计（用量口径） | 约 **9.73 CNY**，在 20 CNY 上限内（D7 上调后） |
| 余额变化（台账） | [private]（试跑后）→ [private]（20:41 收尾）→ [private]（严格判定后）；项目累计 [private] → [private] = 51.97 CNY，未触及告警线 50.01 |
| 无 run 覆盖的余额下降 | 18:11:28→19:17:53 余额降 0.34 CNY，期间无 run 记录（H30 的延迟结算可能，未验证） |

### 异常与失败运行
| run | 现象 | 处理 |
|---|---|---|
| `cx_ho_s2__cx_skill_v2__H30__r1` | `timeout`，wall clock 3955 s（66 分钟），未交表；`usage_complete=false` → tokens 与 cost 记 0 | 未重跑，按 NO_TABLE 计入（UCR=1、MER=1）；H30 是最大任务（78.9k 词） |
| `cx_ho_b__cx_bare__H10__r1` | `error_max_turns`（60 轮），但**已交表**；usage 未记全 → cost 0 | 计入交表样本 |
| `cx_ho_s2__cx_skill_v2__H10__r1` | 同上 | 同上 |
| `cx_ho_b` H07 / H17 / H21 / H27 | 交表且 `parse=json`，但 `valid=0`（引句全命中、UCR=0）；与主实验 bare 里同样 4 个任务同现象 | 如实计入 |
| 高峰跨界 | `cx_ho_s2 H27` 起于 13:59:01、结束 14:00:54，跨入高峰 → 该 run 成本按×2 计价（0.2769 vs 同类约 0.13） | 记录，不重跑（用量口径已反映在 4.0726 中） |
| 密钥审计 | 60 个 run 目录 322 个文件独立扫描：**0 个文件含密钥**；逐 run `key_hits_redacted` 全为 0 | 通过 |

### 与计划的偏离
- **没有裁减**：CX-B 与 CX-S2 都跑满 30 次 ×1（D7 的截断条款未触发），本步用量 9.73 CNY 远低于 20 元上限
- **D7 缓解 (a) 已执行**：真密钥从 `~/.deepseek_env` 移到 `~/.a9proxy.env`（600），旧路径已删除；harness 不改，改由运行时 `HOME` 垫片提供 `$HOME/.deepseek_env → ~/.a9proxy.env` 符号链接，`run_codex.py` 仍能取到密钥
- 复跑方式：`mkdir -p <N>/a9home && ln -s ~/.a9proxy.env <N>/a9home/.deepseek_env`（本次收尾后已删除该垫片目录以清理），再 `HOME=<N>/a9home bash runs/codex/nova_cx_driver.sh`
- **D7 缓解 (b) 已执行**：每批后独立审计（见上表"密钥审计"行），结果写在本节
- **隔离已知局限（接受，D7）**：Codex `workspace-write` 沙箱可读 `~/.a9proxy.env`（改名后仍需遍历家目录才可能发现）与本机 `eval/tasks`（含 held-out `expected_aspects`）；MC5 上无 gold；两次试跑与 60 次运行的 trace 中未见访问工作目录以外的命令
- **执行中断与恢复**：驱动在 13:59 后被外部中断一次（CX-S2 已完成 27/30），恢复后按原顺序续跑，已完成的 run 自动跳过；14:06–18:06 因高峰按规则空等
- **评分执行了两次**：恢复过程中先按单批 `cx_ho` 上报（exp `aa95f4a0…`），随后本会话又按两批 `cx_ho_s2`/`cx_ho_b` 复评（exp `45ebbe15-5ced-4e3e-9ba6-91c81982b1af` / `a061889b-9def-4eef-acf1-cf4dbbf0c20d`）。两次都是确定性 tier-1、不产生 API 花费，数字一致（UCR 0.0152 / 0.0333）；以单批 `cx_ho` 为 canonical，两批 exp 为重复上报
- **驱动脚本两处非 harness 问题**（我的脚本，已修或已记录）：余额探测在 `HOME` 垫片下找不到密钥（已修，H01–H11 因此缺逐 run 余额）；`run_codex.py` 的 `--timeout 1800` 只在解析到新的事件行时才检查，进程无输出时会一直挂（H30 挂了 66 分钟）——这一条属 harness 行为，记录给 Cole，未改
