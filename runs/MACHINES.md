# MACHINES — A9

| 名称 | worker_id | 用途 | 规格 | 使用者 | 登记时间 | 状态 |
|---|---|---|---|---|---|---|
| venus-a9-exp: [machine ID omitted]（Venus） | [machine ID omitted] | **主实验机（用户要求实验优先用 Venus）**：harness + DeepSeek、评测脚本、全部批量实验、Codex 结果回收与同口径评分 | CPU 规格-2（4 CPU / 8G 配额，quotaType 2），RG_olashare_1009_ps，镜像 venus-std-ext-coding:0.5.0（tlinux 2.2，py3.8.8，node v8 需升级） | cole/nova | 2026-11-25 21:29 | 在用；预估使用至 2026-12-20，实验结束即销毁 |
| [machine ID omitted] | [machine ID omitted] | 仅用于 Codex 第二 agent（用户的 Codex 安装在此） | macOS 26.6 arm64，用户自有 | cole/nova | 2026-11-25 | 辅助；Codex 批次已收工 |
| [machine ID omitted]（Venus） | — | 原计划实验隔离机 | 8 CPU / 15Gi，rg-numerous-demo | — | 2026-11-25 | attach 失败（安装脚本 403，平台已知问题），未使用；非本任务创建，未销毁，由用户决定 |

说明：2026-11-25 21:28 用户纠正：实验优先用 Venus，已新建上表 Venus 实例。本实验只调 DeepSeek API，无 GPU 需求；隔离通过每次运行使用全新临时工作目录实现。

## Codex 第二 agent 批次（2026-11-26，已完成）

- 执行机：MC5（用户自有 macOS），工作目录 `~<workspace>/a9cx`
- 时间窗：驱动 12:57:12 起，`cx_skill_v2` 12:57–19:17，`cx_bare` 19:17–20:41；末行 `ALL DONE balance=[private] step_spent=9.039`；串行单进程，全程非高峰
- 规模：60 run（30 个 held-out 任务 × 2 条件 × 1 次，60 轮）；1 个 run（`cx_skill_v2` H30）遇模型流传输错误（`Reconnecting... stream disconnected before completion`），无 `turn.completed`，被 harness 在 3955 s 处终止、未交表
- 产物留档：**Venus** `$A9_RUNS/cx_ho/`（60 个 run 目录 + 评分产物，权威副本，后续复算用）；**MC5** `_stash/{cx_ho_b,cx_ho_s2}.tar.gz`（备份，随机器回收失效）；**项目** `a9_skill/runs/codex/`
- 评分：Venus `report_batch.py --tag cx_ho`，确定性 tier-1 + 本地 minilm，无 API 花费；`exp_id` `aa95f4a0-fc5e-4fc9-a027-bce08b9de54c`
- 回收结论：无新增执行机；Venus 继续保留供分析复算与答辩期间重跑，销毁时间随项目交付再定