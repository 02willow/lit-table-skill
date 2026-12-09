# Codex（C4）试跑记录 — D01，bare + skill_v2 各 1 次（Nova，2026-11-26）

- 机器：MC5 `[machine ID omitted]`。工作目录 `~<workspace>/a9cx`（试跑结束后从 ecc855b1 会话目录整体迁入）
- Codex：Cole 会话目录里的 0.172.0（`60c6ee6b…/a9/tools/npm`，node v22.23.5）。用户全局的 0.149.1 和 `~/.codex` 都没有用、没有动
- 代码：git `64dcd61` 的子集（`harness/codex`、`skill/`、`eval/tasks`、`eval/verify_frozen.py`、`data/MANIFEST.json`），**不含 `eval/gold`**；`run_codex.py` sha256 `c07ad2c0…1160`，未修改
- 论文文本：从 Venus 合并只读目录打包传输（tgz sha256 `02dcbe7b…460c`，两端一致）。148 篇逐个按 MANIFEST 的 txt_sha256 校验，0 个不符；MANIFEST sha256 `e1651849…e1e`，与 Venus 一致；设为只读
- 串行执行，单进程；在 12:00:30 非高峰开始时启动，`peak=false`

| run | exit | 轮数 | 交表 | valid | UCR | MER | quotes ok | 输入 tokens（命中+未命中） | 输出 tokens（含推理） | CNY | 耗时 s | skill 触发 | 运行的 skill 脚本 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| cx_bare D01 | ok | 51 | 是（第 32 轮） | 1 | 0.033 | 0 | 见 scores.jsonl | 1,490,432 + 74,853 | 33,864（推理 13,583） | 0.2401 | 168 | – | – |
| cx_skill_v2 D01 | ok | 37 | 是（第 22 轮） | 1 | 0.000 | 0 | 见 scores.jsonl | 1,033,856 + 68,721 | 31,174（推理 15,833） | 0.2141 | 162 | 是（`cat …/.agents/skills/lit-table/SKILL.md`） | arxiv_meta.py ×2, verify_table.py ×4 |

- 评分：Venus `report_batch.py`，与主实验同口径，exp_id `ac29659b-a299-4aee-8f48-841d559ced1d`
- 核对项（Type-A）：
  - skill 从 `.agents/skills` 被加载 ✔，skill_hash `85c82adfe84ef339` 与冻结一致
  - trace 可解析，`turn.completed` usage 完整（`usage_complete=true`）✔
  - `key_hits_redacted=0` ✔
  - 单次成本 0.21–0.24 元，≤0.30 ✔
- 成本：两次合计 0.454 元（按用量）；余额 [private] → [private]

## 发现的问题（不改 harness，回调 Leader 由 Cole 处理）
1. **隔离不足（读权限）**：`run_codex.py` 使用 `-s workspace-write`，它只限制写，不限制读。我用 `codex sandbox -c sandbox_mode="workspace-write"` 做了不调用模型的探针，结果如下：
   - 沙箱内能读 `~/.deepseek_env`（KEYFILE_READABLE）；
   - 能读本机 repo 副本的 `eval/tasks/heldout/H01.json`（TASKS_READABLE，内含 `expected_aspects`）；
   - 能列出 `~/loom-workspaces`；
   - 不能写工作目录之外的位置（write_blocked）。
   另外，在同一 sandbox 子命令里，父进程的 `DEEPSEEK_API_KEY` 环境变量是可见的。`codex exec` 默认的 shell_environment_policy 会不会剔除名字含 KEY 的变量，我没有验证。
   - MC5 上 `~/` 范围内找不到 `*.gold.json`，所以没有 gold 泄漏的风险。可读的是密钥和任务文件。
   - 两次试跑的 trace 没有出现访问工作目录以外路径的命令（grep `<local environment>`、`deepseek_env` 均无命中；只有 `pwd && ls -la` 和 rg 列 papers/、skills）。
   - 不改 harness 的前提下，我试过用外层 `sandbox-exec` 再套一层屏蔽，失败：`sandbox_apply: Operation not permitted`（Codex 自己的 seatbelt 不能嵌套）。
   - 可能的修法（由 Cole 定）：在 per-run config 里加 `shell_environment_policy`（exclude `*KEY*`），并用 seatbelt 的读权限限制；或者跑 held-out 时把 `eval/tasks` 移出 MC5、由 runner 只接收单个任务的 request/papers 列表（任务文件不落盘到 agent 可读的路径）；README 里写明密钥文件对 agent 可读这一局限。
2. **runner 的小问题**：试跑中 `run_codex.py` 的 `turns` 计数把 `agent_message` 也算作一轮，与 Claude Code 的 `num_turns` 不完全同义（README 已说明“近似”）。只记录，不判断。
