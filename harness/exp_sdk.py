# -*- coding: utf-8 -*-
"""实验进展上报 SDK（loom 版）—— 供实验代码在关键里程碑/指标上报。

对接 loom-server 实验上报端点（/api/v2/exp*），前端「实验」看板实时渲染。

设计目标
--------
让 AI Agent 写实验代码时，几行代码接入实验进展上报，loom 前端按 Agent
声明的图表规格实时渲染看板。

核心特性
--------
1. **零三方依赖**：只用标准库 urllib/threading/json，拷进任何 worker/Venus
   环境即用（实验环境往往装不了包，或装包要走审批）。
2. **批量限流**：高频上报（log_metric / log / set_progress）进内存缓冲，
   默认 60s 窗口把窗口内所有上报整合成一次 /batch 请求推送，
   避免训练循环每 step 一次 HTTP 打爆服务端。
3. **失败不影响实验**：所有网络调用 try/except 兜底；失败事件落本地
   jsonl 缓存，下次成功时重放 —— 实验跑几小时，网络抖动丢一段曲线很难受。
4. **图表规格驱动展示**：Agent 声明「画什么图」，前端照单渲染。
   运行中可 add_chart 动态追加。

⚠️ 与 auto-research 版的差异（本文件是 loom 定制版）
----------------------------------------------------
- **server 必填，沙箱内自动**：loom 不内置默认域名。构造时传 server=，或设
  环境变量 LOOM_EXP_SERVER / AR_EXP_SERVER。地址形如 http://<host>:9000
  （loom-proxy 唯一入口）。缺失时构造直接报错——宁可失败也不静默丢上报。
  **例外：在 loom 沙箱内运行时无需任何配置**——沙箱创建时自动注入本账号
  凭证（环境变量 LOOM_AGENT_TOKEN / LOOM_AGENT_BASE_URL + 凭证文件
  /home/user/.loom/agent-credentials.json），SDK 自动读取，server 与
  worker_token 都不用传。
- **身份头是 X-Loom-User**（auto-research 版是 X-RTX）。rtx 参数保留，
  语义不变：实验按用户隔离，看板只显示当前用户名下的实验。
- **worker_token（lwk_ 常驻凭证）**：loom UI「实验机管理」页签发。构造时传
  worker_token= 或设 LOOM_WORKER_TOKEN，SDK 全链路（注册/上报/查询）走
  Authorization: Bearer，server 从 token 反查归属用户（此时 rtx 仅作展示
  备注，可不传），并且免 cookie —— proxy 入口下也能直接用。
  **沙箱内自动获取**：沙箱注入的 LOOM_AGENT_TOKEN / 凭证文件就是 lwk_
  token，解析链 LOOM_WORKER_TOKEN > LOOM_AGENT_TOKEN > 凭证文件自动兜底，
  Agent 不用从 UI 复制粘贴。
- **project_id 影响看板可见性**：loom 前端列表页按项目过滤，
  注册时不传 project_id 的实验在项目看板列表里**不可见**（详情页可直达）。
  想出现在某个项目的看板里，注册时必须传 project_id。
- 前端已实现的图表类型：line / stat / bar / markdown（其余类型上报数据
  会正常落库，但面板暂显示 TODO——仍可声明，前端后续支持后自动生效）。

图表类型速查（标注 ● 的是 loom 前端当前已渲染的类型）
------------------------------------------------------
  line       折线（时序）  ← log_metric(name, value, step)      ●
  stat       单值大牌      ← log_scalar(name, value)            ●
  bar        分组柱状      ← log_row(chart_id, {...})           ●
  markdown   富文本        ← log_markdown(chart_id, text)       ●
  table      表格          ← log_row(chart_id, {...})
  pie        饼图          ← log_row(chart_id, {name, value})
  heatmap    热力/混淆矩阵 ← log_matrix(chart_id, data, ...)
  histogram  分布直方      ← log_histogram(chart_id, values, bins)
  gallery    图片/产物     ← log_image(...) / log_artifact(...)
  gauge      进度环        ← log_scalar(name, value)

用法（最小接入）
----------------
    from exp_sdk import Experiment

    exp = Experiment()                           # 沙箱/执行机内零配置，名字自动生成
    for epoch in range(n_epochs):
        exp.log({"train_loss": loss, "val_auc": auc}, step=epoch)   # 训练循环体内上报

不改代码时：python exp_sdk.py run -- python train.py ...

图表、里程碑、收尾都由 SDK 自动处理：
- 首次上报的时序指标自动进 line 图：loss/error 类一张，其余一张
- log_scalar 自动进 stat 卡；log_row 等结构化数据按 chart_id 自动建图
- stage_begin 的里程碑名自动追加到时间线
- 进程退出时自动 finish：未捕获异常标 failed，否则标 done
- 退出时在 stderr 末尾打印「实验上报汇总」，并把 exp_id 写进 ./.exp_id

显式传 charts / milestones / 调 finish() 的写法全部保留，行为不变。
"""

from __future__ import annotations

import atexit
import json
import os
import re
import sys
import threading
import time
import urllib.request
import urllib.error

__all__ = ["Experiment", "ExperimentSetupError"]

# 自动出图：名字命中这些片段的时序指标归入「Loss / Error」图，其余归入「指标」图。
# 两类量级通常差一个数量级以上，混在一张图里 loss 会被压成平线。
_LOSS_LIKE = re.compile(r"(loss|error|err\b|_err|mse|mae|rmse|nll|perplexity|ppl)",
                        re.IGNORECASE)
AUTO_LOSS_CHART = "auto_loss"
AUTO_METRIC_CHART = "auto_metrics"
AUTO_STAT_CHART = "auto_kpi"
# 结构化上报的 kind → 自动声明的图表类型
_RECORD_CHART_TYPE = {"row": "bar", "matrix": "heatmap", "histogram": "histogram",
                      "image": "gallery", "artifact": "gallery", "markdown": "markdown"}
REGISTER_RETRIES = 3
# 实验名看不出内容时（test / exp1 / run …）自动补上关键参数
_VAGUE_NAME = re.compile(r"^(test|tmp|demo|exp|experiment|run|trial|unnamed\w*)[-_ ]?\d*$",
                         re.IGNORECASE)
# 命令行里推断总步数的参数名
_TOTAL_STEP_ARGS = ("epochs", "num_epochs", "n_epochs", "max_epochs", "num_train_epochs",
                    "max_steps", "total_steps", "num_steps", "steps", "iterations",
                    "num_iterations", "n_iter", "num_boost_round", "n_estimators")
# 生成实验名时优先展示的超参
_NAME_KEY_ARGS = ("lr", "learning_rate", "bs", "batch_size", "model", "arch", "seed",
                  "epochs", "dropout", "wd", "weight_decay", "optimizer", "dataset")
EXP_ID_FILE = ".exp_id"
EXP_STATUS_FILE = ".exp_status.json"


# 不进「结论」的辅助量：学习率、梯度、动量等过程量没有好坏之分
_AUX_METRIC = re.compile(r"(^lr$|learning_rate|grad|norm|momentum|temperature|epoch|step)",
                         re.IGNORECASE)


def _is_loss_like(name):
    return bool(_LOSS_LIKE.search(str(name)))

# 默认批量窗口：60s。用户诉求就是"1 分钟内的上报整合一起推送"。
DEFAULT_FLUSH_INTERVAL = 60.0
# 缓冲上限：达到即提前 flush。训练循环 1 分钟能产生的指标点通常远小于这个数，
# 但极端情况（每秒几百 step）不能让内存无界增长。
DEFAULT_MAX_BUFFER = 1000
# 单次请求最多带多少事件。再大就分多次发 —— 一个巨型请求失败会丢一整批。
MAX_EVENTS_PER_REQUEST = 500
# 声明支持检查点后，向平台轮询「保存后暂停」指令的间隔（秒）。比批量窗口短，
# 让用户点暂停后不必等满一个 60s 窗口。
CONTROL_POLL_INTERVAL = 10.0
# 继续运行时，平台把上次保存的检查点路径放在这个环境变量里。
RESUME_FROM_ENV = "LOOM_RESUME_FROM"
HTTP_TIMEOUT = 8

# 服务地址：loom 不内置默认域名 —— 部署形态多样（本机/远程/容器），
# 猜一个默认值只会静默打错地方。地址三选一：显式传参 server= >
# 环境变量 LOOM_EXP_SERVER > AR_EXP_SERVER。都没有 = 构造报错。
DEFAULT_SERVER = ""

SERVER_ENV_VARS = ("LOOM_EXP_SERVER", "AR_EXP_SERVER")
# 旧版地址环境变量（兼容读取，不再作为主要入口）。
_LEGACY_SERVER_ENV_VARS = ("AR_BACKEND_BASE_URL",)

USER_ENV_VARS = ("LOOM_EXP_USER", "AR_RTX", "BOX_USER")

# ── 沙箱凭证自动获取（loom feat/sandbox-agent-credentials）─────────────
# loom 沙箱创建时会自动注入**本账号**的 agent token，两处可读（任选其一，
# SDK 解析链会自动兜底，Agent 在沙箱里无需人工复制任何凭证）：
#   1) 环境变量 LOOM_AGENT_TOKEN / LOOM_AGENT_BASE_URL（进程内直接可读）
#   2) 凭证文件 /home/user/.loom/agent-credentials.json（跨进程/重启后可读），
#      结构 {"token": "lwk_...", "base_url": "...", "auth_header": "...",
#            "file_version": 1, "description": "..."}
# 该 token 是 lwk_ 前缀的 worker token，走 Bearer 鉴权，可直接用于实验上报、
# 工作清单、worker 注册等 loom API。
AGENT_TOKEN_ENV = "LOOM_AGENT_TOKEN"
AGENT_BASE_URL_ENV = "LOOM_AGENT_BASE_URL"
# 会话标识（新版 loom 工具沙箱注入；旧服务端没有这几个变量）：
# 实验注册带上 project_id/task_id/session_id 才能挂到项目看板与工作清单。
AGENT_PROJECT_ID_ENV = "LOOM_AGENT_PROJECT_ID"
AGENT_TASK_ID_ENV = "LOOM_AGENT_TASK_ID"
AGENT_SESSION_ID_ENV = "LOOM_AGENT_SESSION_ID"
AGENT_USER_ID_ENV = "LOOM_AGENT_USER_ID"
# 凭证文件路径可被环境变量覆盖（默认值之外的机器如 worker 上也可用 ~ 展开路径）。
AGENT_CREDENTIALS_PATH_ENV = "LOOM_AGENT_CREDENTIALS_PATH"
# 凭证文件的两种落点：
#   沙箱模式 —— 沙箱创建时写 /home/user/.loom/agent-credentials.json（env 也有）
#   本地模式 —— 会话物化时写 {会话工作区}/.loom/agent-credentials.json
#              （本地 bash 继承 server 进程环境，无法逐会话注入 env，只能走文件）
# 本地模式下实验脚本的 cwd 通常就在会话工作区内，从 cwd 逐级向上找即可命中。
CREDENTIALS_RELPATH = os.path.join(".loom", "agent-credentials.json")
CREDENTIALS_UPWARD_LEVELS = 6
DEFAULT_AGENT_CREDENTIALS_PATHS = (
    "/home/user/.loom/agent-credentials.json",           # loom 沙箱默认注入路径
    os.path.expanduser("~/.loom/agent-credentials.json"),  # 其他环境（worker 等）
)

# 凭证文件缓存：None=未读过；(dict, path)=已读，dict 可能为空（无凭证）。
_agent_credentials_cache = None


def _credential_candidates():
    """凭证文件候选路径：显式覆盖 > cwd 及父目录（本地模式）> 固定路径（沙箱模式）。"""
    paths = []
    env_path = os.environ.get(AGENT_CREDENTIALS_PATH_ENV, "").strip()
    if env_path:
        paths.append(env_path)
    try:
        cur = os.path.abspath(os.getcwd())
    except OSError:
        cur = ""
    for _ in range(CREDENTIALS_UPWARD_LEVELS):
        if not cur:
            break
        paths.append(os.path.join(cur, CREDENTIALS_RELPATH))
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    paths.extend(DEFAULT_AGENT_CREDENTIALS_PATHS)
    return paths


def read_agent_credentials():
    """读 loom 注入的凭证文件。

    返回 (credentials_dict, path_used)。无可用凭证（文件不存在/损坏/无 token
    字段）时返回 ({}, "")。只读一次并缓存——凭证文件在进程生命周期内不会变，
    且沙箱内 IO 也别浪费在反复读文件上。任何读取异常都吞掉返回空：凭证解析
    失败不该炸实验，只是少了一级兜底。
    """
    global _agent_credentials_cache
    if _agent_credentials_cache is None:
        _agent_credentials_cache = ({}, "")
        for p in _credential_candidates():
            try:
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict) and data.get("token"):
                    _agent_credentials_cache = (data, p)
                    break
            except (OSError, ValueError):
                continue
    return _agent_credentials_cache


def _resolve_server(server):
    """解析服务地址：显式传参 > LOOM_EXP_SERVER > AR_EXP_SERVER >
    沙箱注入（环境变量 LOOM_AGENT_BASE_URL > 凭证文件 base_url） >
    旧版兼容变量 > 空。

    返回 (server, source)。server 为空字符串表示未配置（构造时抛错）。
    """
    if server:
        return str(server).rstrip("/"), "server 参数"
    for var in SERVER_ENV_VARS:
        v = os.environ.get(var, "").strip()
        if v:
            return v.rstrip("/"), f"环境变量 {var}"
    v = os.environ.get(AGENT_BASE_URL_ENV, "").strip()
    if v:
        return v.rstrip("/"), f"环境变量 {AGENT_BASE_URL_ENV}（沙箱注入）"
    creds, creds_path = read_agent_credentials()
    if creds.get("base_url"):
        return str(creds["base_url"]).rstrip("/"), f"沙箱凭证文件 {creds_path}"
    for var in _LEGACY_SERVER_ENV_VARS:
        v = os.environ.get(var, "").strip()
        if v:
            return v.rstrip("/"), f"环境变量 {var}（旧版兼容）"
    return "", ""


def _resolve_worker_token(worker_token):
    """解析 worker token（Bearer 鉴权）：显式传参 > LOOM_WORKER_TOKEN >
    沙箱注入（环境变量 LOOM_AGENT_TOKEN > 凭证文件 token）。

    返回 (token, source)。token 为空表示无 worker token（回退 cookie/rtx 链路）。
    """
    if worker_token:
        return str(worker_token).strip(), "worker_token 参数"
    v = os.environ.get("LOOM_WORKER_TOKEN", "").strip()
    if v:
        return v, "环境变量 LOOM_WORKER_TOKEN"
    v = os.environ.get(AGENT_TOKEN_ENV, "").strip()
    if v:
        return v, f"环境变量 {AGENT_TOKEN_ENV}（沙箱注入）"
    creds, creds_path = read_agent_credentials()
    if creds.get("token"):
        return str(creds["token"]).strip(), f"沙箱凭证文件 {creds_path}"
    return "", ""


def _creds_session_field(name):
    """凭证文件 session 段取值（新版 loom 写入；旧版无此段返回空串）。"""
    creds, _ = read_agent_credentials()
    session = creds.get("session")
    if isinstance(session, dict) and session.get(name):
        return str(session[name]).strip()
    return ""


def _resolve_context_id(explicit, exp_env, agent_env, creds_field):
    """会话上下文标识解析：显式传参 > 本 SDK 专用变量 > 沙箱注入变量 >
    凭证文件 session 段。

    project_id / task_id / session_id 三者共用此链路：project_id 决定实验
    是否出现在项目看板列表，task_id / session_id 决定实验能否挂到工作清单
    与委派树上。以前这三个都得 agent 从 prompt 手抄进构造参数，漏抄就是
    「实验跑了但看板上找不到」。沙箱既已按会话创建，直接读注入值即可。

    返回 (value, source)；value 为空表示未配置。
    """
    if explicit:
        return str(explicit).strip(), "参数"
    for var in (exp_env, agent_env):
        if not var:
            continue
        v = os.environ.get(var, "").strip()
        if v:
            return v, f"环境变量 {var}"
    v = _creds_session_field(creds_field)
    if v:
        return v, "沙箱凭证文件 session 段"
    return "", ""


def _log(msg):
    """stderr 输出 —— stdout 可能被实验脚本消费，日志走 stderr 安全。
    每行都带 `[exp_sdk]` 前缀：loom 平台按这个前缀把 SDK 消息单独提取给 agent。"""
    for line in str(msg).splitlines() or [""]:
        print(f"[exp_sdk] {line}", file=sys.stderr, flush=True)


def _warn_nice(msg):
    """需要 agent 处理的问题（⚠ 前缀）。"""
    _log(f"⚠ {msg}")


def _fail(msg):
    """上报没有生效（❌ 前缀）：本次曲线不会出现在看板。"""
    _log(f"❌ {msg}")


# ══════════════════════════════════════════════
#  运行上下文：自动记录配置、推断总步数、生成可读实验名
# ══════════════════════════════════════════════

def _parse_argv(argv):
    """把 `--lr 1e-3 --bs=64 --amp` 解析成 {lr: '1e-3', bs: '64', amp: True}。"""
    out, i = {}, 0
    while i < len(argv):
        tok = argv[i]
        if tok.startswith("--") and len(tok) > 2:
            key = tok[2:]
            if "=" in key:
                key, val = key.split("=", 1)
                out[key.replace("-", "_")] = val
            elif i + 1 < len(argv) and not argv[i + 1].startswith("--"):
                out[key.replace("-", "_")] = argv[i + 1]
                i += 1
            else:
                out[key.replace("-", "_")] = True
        i += 1
    return out


def _argparse_namespace():
    """主模块里若有 argparse.Namespace（常见变量名 args / opt / cfg），取出其参数。"""
    main = sys.modules.get("__main__")
    for name in ("args", "opt", "opts", "cfg", "config", "hparams", "FLAGS"):
        obj = getattr(main, name, None)
        if obj is not None and type(obj).__name__ == "Namespace":
            return {k: v for k, v in vars(obj).items()
                    if isinstance(v, (str, int, float, bool)) or v is None}
    return {}


def _git_commit(cwd):
    try:
        import subprocess
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=cwd,
                             capture_output=True, text=True, timeout=3)
        if out.returncode == 0:
            dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"],
                                   cwd=cwd, capture_output=True, text=True, timeout=3)
            return out.stdout.strip() + ("-dirty" if dirty.stdout.strip() else "")
    except Exception:
        pass
    return ""


def _gpu_info():
    visible = os.environ.get("CUDA_VISIBLE_DEVICES", "")
    try:
        import subprocess
        out = subprocess.run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
                             capture_output=True, text=True, timeout=5)
        names = [n.strip() for n in out.stdout.splitlines() if n.strip()]
        if names:
            if visible and visible != "all":
                idx = [int(x) for x in visible.split(",") if x.strip().isdigit()]
                names = [names[i] for i in idx if i < len(names)] or names
            return f"{len(names)}× {names[0]}"
    except Exception:
        pass
    return f"CUDA_VISIBLE_DEVICES={visible}" if visible else ""


_SECRET_NAME = re.compile(r"(token|secret|passw|api[-_]?key|access[-_]?key|cookie|credential|auth)",
                          re.IGNORECASE)
_SECRET_ARG = re.compile(
    r"(--?[\w-]*(?:token|secret|passw|api[-_]?key|access[-_]?key|cookie|credential|auth)[\w-]*"
    r"(?:=|\s+))\S+", re.IGNORECASE)


def _redact_command(command):
    return _SECRET_ARG.sub(lambda m: m.group(1) + "***", command)


def _run_config(argv=None):
    """本次运行的配置快照（命令、超参、代码版本、硬件），写进实验 meta 供看板「配置」页展示。"""
    import platform
    wrapped = argv is not None
    argv = list(sys.argv if argv is None else argv)
    if wrapped and argv and os.path.basename(argv[0]).startswith("python"):
        argv = argv[1:]                       # `python train.py ...` → 脚本名取 train.py
    params = _parse_argv(argv[1:])
    if not wrapped:
        params.update({k: v for k, v in _argparse_namespace().items() if k not in params})
    script = os.path.basename(argv[0]) if argv and argv[0] else ""
    command = " ".join(argv) if wrapped else " ".join([os.path.basename(sys.executable)] + argv)
    cfg = {
        "script": script,
        "command": _redact_command(command)[:1000],
        "params": {k: ("***" if _SECRET_NAME.search(k)
                       else v if isinstance(v, (int, float, bool)) or v is None
                       else str(v)[:200])
                   for k, v in list(params.items())[:60]},
        "git_commit": _git_commit(os.getcwd()),
        "gpu": _gpu_info(),
        "host": platform.node(),
        "python": platform.python_version(),
        "cwd": os.getcwd(),
    }
    return {k: v for k, v in cfg.items() if v not in ("", {}, None)}


def _infer_total_steps(params):
    for key in _TOTAL_STEP_ARGS:
        val = params.get(key)
        try:
            n = int(float(val))
            if n > 0:
                return n
        except (TypeError, ValueError):
            continue
    return 0


def _auto_name(name, cfg):
    """没给名字或名字看不出内容时，用「脚本名 + 关键超参」生成。"""
    params = cfg.get("params") or {}
    keys = [k for k in _NAME_KEY_ARGS if k in params and params[k] not in (True, False, None)]
    tags = " ".join(f"{k}={params[k]}" for k in keys[:3])
    base = os.path.splitext(cfg.get("script") or "")[0]
    if not name:
        return " ".join(p for p in (base or "experiment", tags) if p)[:120]
    if _VAGUE_NAME.match(str(name).strip()) and (tags or base):
        return f"{name} · {tags or base}"[:120]
    return name


def _fmt_duration(seconds):
    seconds = int(seconds)
    if seconds < 60:
        return f"{seconds} 秒"
    if seconds < 3600:
        return f"{seconds // 60} 分钟"
    return f"{seconds // 3600} 小时 {seconds % 3600 // 60} 分钟"


def _fmt_num(v):
    if isinstance(v, float):
        return f"{v:.4g}"
    return str(v)


def _failure_message(exc, tb):
    """失败原因：异常类型 + 消息 + traceback 最后 5 行，看板直接展示。"""
    head = f"{type(exc).__name__}: {exc}"
    if tb is None:
        return head
    try:
        import traceback
        lines = "".join(traceback.format_tb(tb)).rstrip().splitlines()
        return head + "\n" + "\n".join(lines[-5:])
    except Exception:
        return head


def _better(name, a, b):
    """指标 name 下 a 是否优于 b：loss/error 越小越好，其余越大越好。"""
    return a < b if _is_loss_like(name) else a > b


def _to_number(value):
    """tensor / numpy 标量自动取 python 数值；非数值返回 None。"""
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)):
        return value
    for attr in ("item", "tolist"):
        fn = getattr(value, attr, None)
        if callable(fn):
            try:
                v = fn()
                if isinstance(v, (int, float)):
                    return v
            except Exception:
                pass
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


class ExperimentSetupError(RuntimeError):
    """实验没能接入看板（缺地址/鉴权、注册失败）。构造时抛出，避免训练跑完才发现没上报。"""


class Experiment:
    """实验上报句柄。构造即注册（可关掉 auto_register 手动注册）。

    参数
    ----
    server          loom 服务地址，必填（如 http://host:9000）。
                    省略时依次取环境变量 LOOM_EXP_SERVER / AR_EXP_SERVER；
                    都没设则构造报错 —— loom 无内置默认域名，静默丢上报
                    比失败更糟。
    name            实验名（自动注册时必填）
    exp_id, token   已注册实验的 id + 上报凭证（外部注册场景）
    description     一句话说明，列表页副标题显示
    milestones      里程碑计划（字符串列表或 dict 列表）
    charts          图表规格（见 references/charts.md）
    total_steps     总步数，用于 step 推算进度
    project_id      所属项目 id。**看板列表页按项目过滤**——不传的实验
                    在项目看板列表里不可见（详情页可直达）。想上项目
                    看板必传。
    task_id         关联任务 id（落 meta，溯源用）
    session_id      关联会话 id（落 meta，溯源用）
    agent_key       关联 agent 标识（落 meta，溯源用）
    rtx             归属用户（必传）。loom 按 X-Loom-User 隔离实验，
                    看板只显示当前用户名下的实验。省略时依次取
                    LOOM_EXP_USER / AR_RTX / BOX_USER（worker 上不可靠，
                    建议显式传）。
    worker_token    用户在 loom UI 「实验机管理」页签发的 `lwk_` token。
                    SDK 提供时优先用它鉴权（Authorization: Bearer），
                    server 会反查 token 归属用户作为实验 owner（此时
                    X-Loom-User 被忽略，rtx 参数可不传）。省略时读环境
                    变量 LOOM_WORKER_TOKEN。
    flush_interval  批量窗口秒数（默认 60）
    max_buffer      缓冲上限，达到即提前 flush
    cache_dir       失败重放缓存目录，默认 LOOM_EXP_CACHE_DIR 或 cwd
    cookie          走 loom-proxy 入口（浏览器 9000 端口）时的登录凭证，
                    形如 "loom_session=<token>"（浏览器 DevTools 复制）。
                    worker_token 提供时**不需要** cookie（worker token
                    自带鉴权，proxy 不需要查 cookie）。
                    省略时读环境变量 LOOM_EXP_COOKIE。直连 loom-server
                    dev 端口时不需要。
    """

    def __init__(self, server=None, name=None, exp_id=None, token=None,
                 description="", milestones=None, charts=None, total_steps=0,
                 project_id="", task_id="", session_id="", agent_key="", rtx="",
                 worker_token="",
                 flush_interval=DEFAULT_FLUSH_INTERVAL,
                 max_buffer=DEFAULT_MAX_BUFFER, cache_dir=None,
                 auto_register=True, verbose=False, cookie="", config=None):
        # Experiment("实验名") 最小写法：第一个位置参数不是 URL 时当作实验名。
        if server and name is None and "://" not in str(server):
            server, name = None, server
        # server 必填（loom 无内置默认域名）：显式传参 > 环境变量 > 沙箱注入。
        resolved, src = _resolve_server(server)
        if not resolved:
            msg = ("未接入实验看板：找不到 loom 服务地址。"
                   "修法：用 remote_bash 在执行机上运行（自动下发 LOOM_AGENT_BASE_URL），"
                   "或在 loom 沙箱内运行；其他环境显式传 server=\"http://<host>:9000\"。")
            _fail(msg)
            raise ExperimentSetupError(msg)
        self.server = resolved
        if verbose and src != "server 参数":
            _log(f"服务地址来自 {src}: {self.server}")
        # cookie：走 loom-proxy（浏览器入口，9000 等端口）时鉴权靠
        # loom_session cookie。SDK 无浏览器上下文，需显式传（如
        # "loom_session=<token>"，从浏览器 DevTools 复制）或设环境变量
        # LOOM_EXP_COOKIE。直连 loom-server dev 端口时不需要。
        self.cookie = cookie or os.environ.get("LOOM_EXP_COOKIE", "")
        # 配置快照（命令行、超参、git、GPU）：看板「配置」页展示，也用于命名与进度推断。
        self.config = _run_config()
        if config and config.get("__argv__"):
            self.config = _run_config(config["__argv__"])
            config = {k: v for k, v in config.items() if k != "__argv__"}
        if config:
            self.config.setdefault("params", {}).update(
                {k: ("***" if _SECRET_NAME.search(k) else v) for k, v in dict(config).items()
                 if isinstance(v, (str, int, float, bool)) or v is None})
        self.name = _auto_name(name, self.config) if not exp_id else name
        self.exp_id = exp_id
        self.token = token
        self.description = description
        self.milestones = list(milestones or [])
        self.charts = list(charts or [])
        self.total_steps = int(total_steps or 0) or _infer_total_steps(
            self.config.get("params") or {})
        self._total_inferred = not total_steps
        # project_id / task_id / session_id：沙箱内自动解析（见
        # _resolve_context_id）。project_id 决定实验是否上项目看板列表，
        # task_id/session_id 决定能否挂到工作清单与委派树上。
        self.project_id, pid_src = _resolve_context_id(
            project_id, "LOOM_EXP_PROJECT_ID", AGENT_PROJECT_ID_ENV, "project_id")
        self.task_id, tid_src = _resolve_context_id(
            task_id, "LOOM_EXP_TASK_ID", AGENT_TASK_ID_ENV, "task_id")
        self.session_id, sid_src = _resolve_context_id(
            session_id, "LOOM_EXP_SESSION_ID", AGENT_SESSION_ID_ENV, "session_id")
        if verbose:
            for label, value, src in (("project_id", self.project_id, pid_src),
                                      ("task_id", self.task_id, tid_src),
                                      ("session_id", self.session_id, sid_src)):
                if value and src != "参数":
                    _log(f"{label} 来自 {src}: {value}")
        self.agent_key = agent_key
        # 归属用户：loom 身份头是 X-Loom-User。rtx 参数名保留（语义一致：
        # 实验按用户隔离）。环境变量兜底顺序：
        # 显式传参 > LOOM_EXP_USER > AR_RTX > BOX_USER > 沙箱注入 LOOM_AGENT_USER_ID。
        self.rtx = rtx or ""
        if not self.rtx:
            for var in USER_ENV_VARS + (AGENT_USER_ID_ENV,):
                v = os.environ.get(var, "").strip()
                if v:
                    self.rtx = v
                    break
        # worker_token：优先用 Bearer 鉴权（新方案）；server 端会从 token
        # 反查 user_id 作为实验归属，此时 rtx 仅作展示备注（不影响归属）。
        # 解析链：显式传参 > LOOM_WORKER_TOKEN > 沙箱注入（LOOM_AGENT_TOKEN
        # 环境变量 > 凭证文件 /home/user/.loom/agent-credentials.json）。
        # 在 loom 沙箱内运行时三者都不用配，SDK 自动取到本账号 token。
        self.worker_token, wt_src = _resolve_worker_token(worker_token)
        if verbose and self.worker_token and wt_src != "worker_token 参数":
            _log(f"worker token 来自 {wt_src}")
        self.flush_interval = float(flush_interval)
        self.max_buffer = int(max_buffer)
        self.verbose = verbose

        self._buf = []
        self._buf_lock = threading.Lock()
        self._flush_lock = threading.Lock()
        self._reg_lock = threading.Lock()
        self._closed = False
        self._finished = False      # 是否已 finish（close 兜底判定用）
        self._cur_stage = None      # 当前 stage 名（stage_progress 用）

        if cache_dir is None:
            cache_dir = (os.environ.get("LOOM_EXP_CACHE_DIR")
                         or os.environ.get("AR_EXP_CACHE_DIR")
                         or os.getcwd())
        try:
            os.makedirs(cache_dir, exist_ok=True)
        except Exception:
            cache_dir = "."
        self._cache_dir = cache_dir
        self._cache_path = None     # 拿到 exp_id 后才定（按实验隔离缓存）

        # ── 调用统计：自动出图、回放检测与退出汇总都基于它 ──────────
        self._stat_metrics = {}     # name -> 调用次数
        self._stat_metric_steps = {}  # name -> set(steps)，用于检测回放式上报
        self._stat_metric_first_ts = {}  # name -> 首次调用时间
        self._stat_metric_last_ts = {}   # name -> 最后一次调用时间
        # 回放检测的"豁免标记"：调用方显式声明这是高频训练循环时跳过误报
        # （XGB/LightGBM/小网络快速训练单步 <100ms 完全正常，见 _replay_check）
        self._replay_exempt = False
        self._replay_whitelisted = set()  # 逐指标豁免（on_step 高频回调里上报的）
        self._stat_flushes = 0   # 成功网络推送次数（回放检测的辅助信号）
        self._stat_stages = set()   # 上报过（begin/end）的里程碑名
        self._stat_scalars = set()
        self._stat_rows = set()     # 用过 log_row 的 chart_id
        self._summary_printed = False
        self._todos = []            # finish 对账出的待办，汇总时打印
        self._todos_keys = set()    # 去重：同类待办只记一次
        self._auto_chart_ids = set()  # SDK 自动声明过的图（避免重复声明）
        self._first_push_reported = False
        self._rejected_events = 0   # 400 被拒丢弃的事件数
        self._auth_failed = False
        self._final_status = None
        # 结论与进度：每个时序指标的最优/最新值，按 total_steps 推算进度与剩余时间
        self._best = {}             # name -> (value, step)
        self._last = {}             # name -> (value, step)
        self._auto_step = {}        # name -> 下一个自动 step（未传 step 时用）
        self._log_calls = 0         # exp.log({...}) 调用次数（批量上报的自动 step）
        self._max_step = None
        self._progress_sent = -1
        self._manual_progress = False
        self._started_at = time.time()
        self._eta_base = None       # 本进程第一次推进度时已完成的步数（继续运行时不为 0）
        # 检查点协议（科研算力页「保存后暂停」）：见 on_checkpoint()。
        self._checkpoint_cb = None
        self._checkpoint_event = threading.Event()
        self._paused_by_platform = False
        self._control_thread = None
        # 在 `exp_sdk run` 包装器里运行时，沿用包装器注册的实验，不重复注册
        wrapped_id = os.environ.get("LOOM_EXP_WRAPPED_ID", "")
        wrapped_token = os.environ.get("LOOM_EXP_WRAPPED_TOKEN", "")
        if auto_register and not exp_id and wrapped_id and wrapped_token:
            self.exp_id, self.token = wrapped_id, wrapped_token
            exp_id = wrapped_id
            self._cache_path = os.path.join(self._cache_dir, f".exp_cache_{wrapped_id}.jsonl")
            _log(f"✅ 已接入实验看板 exp_id={wrapped_id}（沿用 exp_sdk run 的实验）")
            if self.charts:
                self._enqueue({"type": "chart", "charts": list(self.charts)})
        # 自己注册（或接管包装器）的实验按退出原因自动收尾；外部注册的未 finish 即标 failed
        self._owns_lifecycle = bool(auto_register and (not exp_id or wrapped_id == exp_id))

        if auto_register and not self.exp_id:
            self.ensure_registered(raise_on_fail=True)
        _install_exit_hooks()
        _LIVE.append(self)

        # 后台定时 flush 线程：窗口到期就把缓冲推出去
        self._stop = threading.Event()
        self._worker = threading.Thread(target=self._flush_loop, daemon=True,
                                        name="exp-sdk-flush")
        self._worker.start()

    # ══════════════════════════════════════════════
    #  注册
    # ══════════════════════════════════════════════

    def ensure_registered(self, raise_on_fail=False):
        """未提供 exp_id 时在服务端注册，返回 exp_id。

        网络/5xx 失败重试 REGISTER_RETRIES 次。仍失败时：raise_on_fail=True
        （构造路径）抛 ExperimentSetupError，否则返回 None。
        """
        if self.exp_id and self.token:
            return self.exp_id
        with self._reg_lock:
            if self.exp_id and self.token:
                return self.exp_id
            # 键名用 camelCase：loom-server RegisterExperimentBody 带
            # #[serde(rename_all = "camelCase")]，只认 totalSteps/projectId/
            # sessionId/agentKey（无 snake_case alias）。
            payload = {
                "name": self.name or "unnamed_experiment",
                "description": self.description,
                "milestones": self.milestones,
                "charts": self.charts,
                "totalSteps": self.total_steps,
                "projectId": self.project_id,
                "taskId": self.task_id,
                "sessionId": self.session_id,
                "agentKey": self.agent_key,
                "config": self.config,
                # 实验机启动作业时注入；用于把实验与远程作业、机器关联。不在
                # 实验机作业里运行时为 None，服务端按无关联处理。
                "jobId": os.environ.get("LOOM_JOB_ID") or None,
            }
            status, body = None, ""
            for attempt in range(REGISTER_RETRIES):
                # worker_token 场景注册也必须带 Bearer（proxy 入口在登录墙内）。
                status, body = self._http("POST", "/api/v2/exps", payload,
                                          with_token=bool(self.worker_token),
                                          with_rtx=True)
                if status in (200, 201) or status in (400, 401, 403, 404, 409, 422):
                    break
                time.sleep(1.5 * (attempt + 1))
            if status in (200, 201):
                try:
                    data = json.loads(body)
                    # loom 返回 camelCase（expId/reportToken），兼容旧版 snake_case。
                    self.exp_id = (data.get("expId") or data.get("exp_id")
                                   or self.exp_id)
                    self.token = (data.get("reportToken")
                                  or data.get("report_token") or self.token)
                except Exception as e:
                    body = f"响应解析失败: {e}"
            if self.exp_id:
                self._cache_path = os.path.join(
                    self._cache_dir, f".exp_cache_{self.exp_id}.jsonl")
                self._persist_handle()
                self._write_status("running")
                self._announce_registered()
                return self.exp_id
            msg = self._register_failure_message(status, body)
            _fail(msg)
            if raise_on_fail:
                raise ExperimentSetupError(msg)
            return None

    def _register_failure_message(self, status, body):
        detail = str(body or "")[:200]
        if status in (401, 403):
            fix = ("鉴权失败。用 remote_bash 在执行机上运行（自动下发 24h 凭证）；"
                   "凭证过期就重新用 remote_bash 启动，不要复用旧环境变量")
        elif status is None:
            fix = f"连不上 {self.server}。确认在 loom 执行机/沙箱内运行，或检查 server 地址"
        elif status == 404:
            fix = f"{self.server} 没有实验接口。确认 server 指向 loom（形如 http://<host>:9000）"
        else:
            fix = "服务端异常，稍后重跑；反复出现请把这行报给 Leader"
        return (f"未接入实验看板：注册失败 status={status} {detail}。修法：{fix}。"
                "本次曲线不会出现在看板，修好后再开训练。")

    def dashboard_path(self):
        """前端看板路径（项目「实验」页）。没有 project_id 时只能按 exp_id 搜。"""
        if not self.exp_id:
            return ""
        if self.project_id:
            return f"/project/{self.project_id}/experiments/tracked--{self.exp_id}"
        return f"exp_id={self.exp_id}"

    def _announce_registered(self):
        _log(f"✅ 已接入实验看板 exp_id={self.exp_id} 看板={self.dashboard_path()}")
        if not self.project_id:
            _warn_nice("没拿到 project_id：实验不会出现在项目「实验」列表。"
                       "修法：构造时传 project_id=<项目id>（见本轮 prompt 的 <session_context>）")

    def _exp_id_path(self):
        return os.path.join(self._cache_dir, EXP_ID_FILE)

    def _write_status(self, status, todos=None):
        """把 exp_id 与上报状态写到运行目录，nova/leader 用 cat 即可核对。"""
        try:
            with open(self._exp_id_path(), "w", encoding="utf-8") as f:
                f.write(f"{self.exp_id}\n")
            with open(os.path.join(self._cache_dir, EXP_STATUS_FILE), "w",
                      encoding="utf-8") as f:
                json.dump({"exp_id": self.exp_id, "name": self.name,
                           "status": status, "dashboard": self.dashboard_path(),
                           "metrics": {k: v for k, v in self._stat_metrics.items()},
                           "todos": todos or [], "updated_at": int(time.time())},
                          f, ensure_ascii=False, indent=1)
        except Exception:
            pass

    def _handle_path(self):
        """凭证落盘路径。见 _persist_handle 的说明。"""
        if not self.exp_id:
            return None
        return os.path.join(self._cache_dir, f".exp_handle_{self.exp_id}.json")

    def _persist_handle(self):
        """把 exp_id + token 落盘。

        为什么必须落盘：token 只在注册时返回一次，之前只活在进程内存里。
        GPU 实验被 OOM/抢占 kill -9 时进程直接消失，token 随之丢失，实验
        永远卡在 running —— 想补报或标 failed 都做不到，只能删掉重跑。
        落一个 .exp_handle_<id>.json 到 cache_dir，重跑脚本或人工 curl 都能
        捡回来。文件权限设 0600（token 是凭证，不该被同机其他用户读到）。
        """
        p = self._handle_path()
        if not p:
            return
        try:
            with open(p, "w", encoding="utf-8") as f:
                json.dump({"exp_id": self.exp_id, "token": self.token,
                           "server": self.server, "name": self.name,
                           "rtx": self.rtx, "created_at": int(time.time())},
                          f, ensure_ascii=False)
            try:
                os.chmod(p, 0o600)
            except Exception:
                pass
        except Exception:
            pass

    @staticmethod
    def load_handle(exp_id=None, cache_dir=None):
        """从落盘的 handle 恢复一个可续报的 Experiment（token 已丢失时用）。

            exp = Experiment.load_handle()            # 目录里只有一个就自动认
            exp = Experiment.load_handle("exp_xxx")   # 指定
            exp.finish("failed", message="进程 OOM")

        找不到返回 None —— 此时改用归属人身份收尾：
            POST /api/v2/exp/<id>/finish   带 X-Loom-User 头（不需要 token）
        """
        cache_dir = cache_dir or os.getcwd()
        try:
            files = [f for f in os.listdir(cache_dir)
                     if f.startswith(".exp_handle_") and f.endswith(".json")]
        except Exception:
            return None
        if not files:
            return None
        if exp_id:
            want = f".exp_handle_{exp_id}.json"
            files = [f for f in files if f == want]
            if not files:
                return None
        if len(files) > 1 and not exp_id:
            _warn_nice(f"cache_dir 里有 {len(files)} 个 handle 文件，"
                       f"取最新的（其余手动清理）：{files}")
            files.sort(key=lambda f: os.path.getmtime(
                os.path.join(cache_dir, f)), reverse=True)
        try:
            with open(os.path.join(cache_dir, files[0]),
                      "r", encoding="utf-8") as f:
                h = json.load(f)
            exp = Experiment(
                server=h.get("server") or "",
                name=h.get("name") or "",
                exp_id=h.get("exp_id"),
                token=h.get("token"),
                rtx=h.get("rtx") or "",
                auto_register=False)
            return exp
        except Exception as e:
            _log(f"读取 handle 失败: {e}")
            return None

    def _http(self, method, path, payload=None, with_token=True, with_rtx=False):
        url = f"{self.server}{path}"
        data = None
        headers = {"Content-Type": "application/json"}
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        # 鉴权优先级：worker_token (Bearer) > report_token (X-Exp-Token)。
        # 前者是用户在 UI 签发的 lwk_ 常驻凭证，后者是注册时 server 返回的
        # 一次性 token（持久化于 cache_dir 的 .exp_handle_<id>.json）。SDK
        # 优先用 worker_token（用户提供的、跨实验通用）；缺失时回退到
        # register 时给的 report_token（实验生命周期内短期）。
        if with_token and self.worker_token:
            headers["Authorization"] = f"Bearer {self.worker_token}"
        elif with_token and self.token:
            headers["X-Exp-Token"] = self.token
        # loom-proxy 入口靠 loom_session cookie 鉴权（proxy 会剔除客户端
        # 伪造的 x-loom-user 头、自己 stamp 权威身份）。worker_token 已携带
        # 身份时 cookie 可不传——两者互斥。直连 loom-server 时 cookie 一般
        # 为空，不发送该头。
        if self.cookie and with_rtx and not self.worker_token:
            headers["Cookie"] = self.cookie
        # loom 身份头是 X-Loom-User（不是旧版的 X-RTX）。
        # 用 worker_token 时 server 反查 token 归属用户，X-Loom-User 会被
        # 忽略；仅在没有 Bearer 鉴权时才需要（dev 直连 loom-server）。
        if with_rtx and self.rtx and not self.worker_token:
            headers["X-Loom-User"] = self.rtx
        req = urllib.request.Request(url, data=data, method=method,
                                     headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as resp:
                return resp.status, resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            try:
                return e.code, e.read().decode("utf-8", "replace")
            except Exception:
                return e.code, ""
        except Exception as e:
            return None, str(e)

    # ══════════════════════════════════════════════
    #  缓冲 / 批量 flush（限流核心）
    # ══════════════════════════════════════════════

    def _enqueue(self, event, flush_now=False):
        """入缓冲。上报永不抛异常 —— 实验本身比上报重要得多。"""
        if self._closed:
            return
        try:
            with self._buf_lock:
                self._buf.append(event)
                over = len(self._buf) >= self.max_buffer
            if flush_now or over:
                self.flush()
        except Exception as e:
            if self.verbose:
                _log(f"入队失败: {e}")

    def _flush_loop(self):
        while not self._stop.wait(self.flush_interval):
            try:
                self.flush()
            except Exception as e:
                if self.verbose:
                    _log(f"定时 flush 失败: {e}")

    def flush(self):
        """把当前缓冲的事件一次性推送。线程安全，失败落本地缓存。"""
        with self._flush_lock:
            with self._buf_lock:
                if not self._buf:
                    self._replay_cache()
                    return
                events, self._buf = self._buf, []
            if not self.exp_id:
                self.ensure_registered()
            if not self.exp_id:
                self._append_cache(events)   # 连注册都没成，先存着
                return
            # 分片发送：单请求上限 MAX_EVENTS_PER_REQUEST
            for i in range(0, len(events), MAX_EVENTS_PER_REQUEST):
                chunk = events[i:i + MAX_EVENTS_PER_REQUEST]
                status, body = self._http(
                    "POST", f"/api/v2/exp/{self.exp_id}/batch",
                    {"events": chunk})
                if status in (200, 201):
                    # 网络推送成功计数：回放检测用它区分"真实训练期间数据
                    # 已上板"与"纯内存回放后才推"（见 _self_check 第 3 条）
                    self._stat_flushes += 1
                    self._report_first_push()
                    # 服务端可能部分落库失败（返回 200 + errors）。
                    # 不重放（重放会撞同一个服务端问题、缓存无限膨胀），
                    # 但必须喊出来 —— 否则数据静默少了没人知道。
                    try:
                        reply = json.loads(body) or {}
                        errs = reply.get("errors")
                    except Exception:
                        reply, errs = {}, None
                    self._handle_control(reply)
                    if errs:
                        _log(f"⚠ 服务端部分落库失败（已接收但未全部写入）：{errs}")
                    elif self.verbose:
                        _log(f"已推送 {len(chunk)} 条事件")
                elif status == 400:
                    # 内容被判定无效：重放也不会变有效，丢弃并明确告知。
                    self._rejected_events += len(chunk)
                    _fail(f"上报被拒（400，已丢弃 {len(chunk)} 条）：{str(body)[:200]}。"
                          "这部分数据不会出现在看板，按报错修改上报内容后重跑")
                elif status in (401, 403):
                    self._append_cache(chunk)
                    if not self._auth_failed:
                        self._auth_failed = True
                        _fail(f"上报鉴权失败 status={status}（已落本地缓存 {len(chunk)} 条）。"
                              "凭证可能已过期（执行机凭证 24h）。修法：重新用 remote_bash 启动；"
                              "已上报的曲线保留，缓存会在下次成功时补推")
                elif status in (500, 502, 503, 504):
                    # 服务端错误：可能是暂时的（重启/超时），也可能是确定性
                    # bug（如 SQL 语法不兼容）。落缓存重试，但把状态码打出来
                    # —— 反复看到同一个 500 就该去查服务端日志，而不是等它自愈。
                    _log(f"⚠ 服务端错误 status={status}，已落本地缓存 "
                         f"({len(chunk)} 条)，将重试。若反复出现请检查服务端"
                         f"日志（可能是确定性 bug 而非网络抖动）: {str(body)[:200]}")
                    self._append_cache(chunk)
                else:
                    _log(f"上报失败 status={status}，已落本地缓存 "
                         f"({len(chunk)} 条): {str(body)[:120]}")
                    self._append_cache(chunk)
            self._replay_cache()

    # ── 本地缓存重放（网络抖动不丢数据）──
    def _cache_file(self):
        if not self._cache_path and self.exp_id:
            self._cache_path = os.path.join(
                self._cache_dir, f".exp_cache_{self.exp_id}.jsonl")
        return self._cache_path

    def _append_cache(self, events):
        path = self._cache_file()
        if not path:
            return
        try:
            with open(path, "a", encoding="utf-8") as f:
                for e in events:
                    f.write(json.dumps(e, ensure_ascii=False) + "\n")
        except Exception:
            pass

    def _replay_cache(self):
        path = self._cache_file()
        if not path or not os.path.exists(path) or not self.exp_id:
            return
        try:
            pending = []
            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        pending.append(json.loads(line))
                    except Exception:
                        continue
            if not pending:
                os.remove(path)
                return
            ok_all = True
            for i in range(0, len(pending), MAX_EVENTS_PER_REQUEST):
                chunk = pending[i:i + MAX_EVENTS_PER_REQUEST]
                status, _ = self._http("POST",
                                       f"/api/v2/exp/{self.exp_id}/batch",
                                       {"events": chunk})
                if status not in (200, 201):
                    ok_all = False
                    break
            if ok_all:
                os.remove(path)
                if self.verbose:
                    _log(f"已重放 {len(pending)} 条缓存事件")
        except Exception:
            pass

    def _report_first_push(self):
        if self._first_push_reported or not self._stat_metrics:
            return
        self._first_push_reported = True
        pts = sum(self._stat_metrics.values())
        names = ", ".join(sorted(self._stat_metrics)[:6])
        _log(f"✅ 首批曲线已上看板：{names}（{pts} 点）")

    def close(self):
        """flush 剩余缓冲、停止后台线程，并在 stderr 末尾打印上报汇总。atexit 自动调用。

        进程退出时实验还没 finish → 自动收尾：未捕获异常 / 非零退出码 / SIGTERM
        标 failed（或 cancelled），否则标 done。SIGKILL/OOM 走不到这里，靠
        handle 落盘 + owner 收尾。
        """
        if self._closed:
            return
        try:
            if not self._finished and self.exp_id and not self._paused_by_platform:
                if self._owns_lifecycle:
                    status, message = self._auto_finish_status()
                else:
                    # 外部注册的实验（传入 exp_id / load_handle）保持旧语义
                    status, message = "failed", "实验进程退出但未调用 finish()（SDK atexit 兜底）"
                self._finish_events(status, message, None)
            self._closed = True
            self._stop.set()
            with self._buf_lock:
                pending = list(self._buf)
                self._buf = []
            unsent = 0
            if pending and self.exp_id:
                for i in range(0, len(pending), MAX_EVENTS_PER_REQUEST):
                    chunk = pending[i:i + MAX_EVENTS_PER_REQUEST]
                    status, _ = self._http(
                        "POST", f"/api/v2/exp/{self.exp_id}/batch",
                        {"events": chunk})
                    if status in (200, 201):
                        self._stat_flushes += 1
                    else:
                        unsent += len(chunk)
                        self._append_cache(chunk)
            self._print_summary(unsent)
            # 正常收尾后清掉 handle 文件（凭证不必留在磁盘上）
            if not unsent:
                p = self._handle_path()
                try:
                    if p and os.path.exists(p):
                        os.remove(p)
                except Exception:
                    pass
        except Exception:
            self._closed = True
        finally:
            try:
                _LIVE.remove(self)
            except ValueError:
                pass

    def _auto_finish_status(self):
        exc = _EXIT_STATE.get("exc")
        code = _EXIT_STATE.get("code")
        if exc is not None:
            if isinstance(exc, KeyboardInterrupt):
                return "cancelled", "进程被中断（KeyboardInterrupt）"
            return "failed", _failure_message(exc, _EXIT_STATE.get("tb"))
        if _EXIT_STATE.get("signal"):
            return "cancelled", f"进程收到 {_EXIT_STATE['signal']}"
        if code not in (None, 0):
            return "failed", f"进程退出码 {code}"
        return "done", ""

    def headline(self):
        """一句话结论：每个指标的最优值与最新值（loss/error 取最小，其余取最大）。"""
        parts = []
        names = [n for n in self._best if not _AUX_METRIC.search(n)]
        # 先验证集/评估指标，再训练指标；同类里非 loss 在前
        rank = lambda n: (not re.search(r"(val|valid|eval|test|dev)", n, re.I),
                          _is_loss_like(n), n)
        for name in sorted(names, key=rank):
            bv, bs = self._best[name]
            lv, ls = self._last.get(name, (bv, bs))
            seg = f"{name} 最佳 {_fmt_num(bv)} @ step {bs}"
            if (lv, ls) != (bv, bs):
                seg += f"（最新 {_fmt_num(lv)}）"
            parts.append(seg)
        return "；".join(parts[:4])

    def _final_metrics_auto(self):
        out = {}
        for name, (bv, _) in self._best.items():
            if not _AUX_METRIC.search(name):
                out[f"best_{name}"] = bv
        for name, (lv, _) in self._last.items():
            out[f"last_{name}"] = lv
        return out

    def _print_summary(self, unsent):
        if self._summary_printed or not self.exp_id:
            return
        self._summary_printed = True
        todos = list(self._todos)
        if not self._stat_metrics and not self._stat_scalars and not self._stat_rows:
            todos.append("没有上报任何数据：在训练循环里 exp.log({\"loss\": loss, ...})，"
                         "或用 python -m exp_sdk run -- <命令> 从日志自动解析")
        if unsent:
            todos.append(f"{unsent} 条事件未送达（已缓存到 {self._cache_dir}）："
                         "看上方 ❌ 行的原因，修好后重新运行会自动补推")
        if self._rejected_events:
            todos.append(f"{self._rejected_events} 条事件被服务端拒收，按上方 ❌ 行修改后重跑")
        curves = ", ".join(f"{k} {v}点" for k, v in sorted(self._stat_metrics.items())[:8])
        _log("===== 实验上报汇总 =====")
        _log(f"exp_id={self.exp_id} 状态={self._final_status or 'running'} "
             f"看板={self.dashboard_path()}")
        _log(f"曲线：{curves or '无'}")
        if self._best:
            _log(f"结论：{self.headline()}")
        if todos:
            _log("待办（交付前处理）：")
            for i, todo in enumerate(todos, 1):
                _log(f"  {i}) {todo}")
        else:
            _log("待办：无")
        self._write_status(self._final_status or "running", todos)

    # ══════════════════════════════════════════════
    #  上报 API — 时序指标（line 图）
    # ══════════════════════════════════════════════

    def log_metric(self, name, value, step=None):
        """记录一个时序指标点（line 图数据源）。高频调用会被缓冲批量推送。

        value 可以是 tensor / numpy 标量（自动取数值）；step 省略时按该指标的调用次数递增。
        """
        num = _to_number(value)
        if num is None:
            return
        if num != num or num in (float("inf"), float("-inf")):   # JSON 不合法，会拖累整批上报
            self._note_nan(name)
            return
        if step is None:
            step = self._auto_step.get(name, 0)
        self._auto_step[name] = step + 1
        now = time.time()
        self._stat_metrics[name] = self._stat_metrics.get(name, 0) + 1
        self._stat_metric_steps.setdefault(name, set()).add(step)
        if name not in self._stat_metric_first_ts:
            self._stat_metric_first_ts[name] = now
        self._stat_metric_last_ts[name] = now
        self._last[name] = (num, step)
        best = self._best.get(name)
        if best is None or _better(name, num, best[0]):
            self._best[name] = (num, step)
        # 没有 line 图承载这个指标时自动建图（loss/error 一张，其余一张）。
        self._ensure_metric_chart(name)
        self._enqueue({"type": "metric", "name": name, "step": step, "value": num})
        self._track_progress(step)
        self._checkpoint_safe_point()

    def log(self, message=None, level="info", step=None, **metrics):
        """两种用法：

        - ``exp.log({"loss": l, "auc": a})`` / ``exp.log(loss=l, auc=a)``：同一步批量记指标，
          step 省略时自动递增（每次调用 +1）
        - ``exp.log("文本", level="error")``：日志流里记一行（前端高亮 error）
        """
        if isinstance(message, dict) or (message is None and metrics):
            values = dict(message or {})
            values.update(metrics)
            if step is None:
                step = self._log_calls
            self._log_calls = max(self._log_calls, step + 1)
            for k, v in values.items():
                self.log_metric(k, v, step=step)
            return
        self._enqueue({"type": "log", "level": level, "message": str(message)})

    def _note_nan(self, name):
        key = f"nan:{name}"
        if key in self._todos_keys:
            return
        self._todos_keys.add(key)
        msg = f"指标 '{name}' 出现 NaN/Inf，该点未上报。检查学习率、梯度裁剪或数据"
        _warn_nice(msg)
        self._todos.append(msg)

    def _track_progress(self, step):
        """有 total_steps 时按最大 step 推进度与剩余时间；整 5% 才推一次，避免刷屏。"""
        if self._max_step is None or step > self._max_step:
            self._max_step = step
        if self.total_steps <= 0 or self._manual_progress:
            return
        if self._total_inferred and self._max_step > self.total_steps:
            self.total_steps = 0
            self._enqueue({"type": "progress", "action": f"step {self._max_step}"})
            return
        done = min(self._max_step + 1, self.total_steps)
        # 速度只按本进程跑过的步数算：从检查点继续时，恢复前的步数不是这段时间里跑的，
        # 算进去会把速度高估几十倍，剩余时间随之严重偏短。起点必须在本进程上报的第一步就记下，
        # 不能等到第一次推进度时再记——那样此前跑过的步数全被当成没跑，剩余时间又会严重偏长。
        if self._eta_base is None:
            self._eta_base = done - 1
        pct = int(done * 100 / self.total_steps)
        if pct < self._progress_sent + 5 and done < self.total_steps:
            return
        self._progress_sent = pct
        ran = done - self._eta_base
        elapsed = time.time() - self._started_at
        eta = elapsed / ran * (self.total_steps - done) if ran > 0 else 0
        action = f"step {done}/{self.total_steps}"
        if done < self.total_steps and eta > 0:
            action += f" · 预计还剩 {_fmt_duration(eta)}"
        self._enqueue({"type": "progress", "progress": pct, "action": action,
                       "step": self._max_step})

    def best(self, name=None):
        """当前最优值：best("val_auc") → (value, step)；不传 name 返回全部。"""
        return self._best.get(name) if name else dict(self._best)

    def declare_fast_loop(self, metrics=None):
        """声明本实验存在高频训练循环，豁免回放误报检测。

        适用场景：XGBoost / LightGBM / 小网络等单步 <100ms 的快速训练——
        几百轮迭代在 2s 内打完是常态，不是训后回放。此时调用本方法跳过
        finish 时的回放检查（或传 metrics=[...] 只豁免指定指标）。

        注意：豁免的是【误报】检查，不是上报义务本身——你仍应在训练
        循环体内逐轮调用 log_metric（数据经 60s 窗口批量推，训练期间
        看板照样有曲线），而不是训完再回放。
        """
        if metrics:
            self._replay_whitelisted.update(metrics)
        else:
            self._replay_exempt = True

    def log_metrics(self, metrics, step=None):
        """同一步批量记录多个时序指标。metrics = {name: value}；等价于 exp.log(metrics)。"""
        self.log(dict(metrics or {}), step=step)

    # ══════════════════════════════════════════════
    #  框架接入：一行把训练框架的日志接到看板（不 import 框架本身）
    # ══════════════════════════════════════════════

    def hf_callback(self):
        """HuggingFace Trainer：``Trainer(..., callbacks=[exp.hf_callback()])``。"""
        from transformers import TrainerCallback   # noqa: 延迟导入
        exp = self

        class _LoomCallback(TrainerCallback):
            def on_train_begin(self, args, state, control, **kw):
                if not exp.total_steps and getattr(state, "max_steps", 0):
                    exp.total_steps = int(state.max_steps)

            def on_log(self, args, state, control, logs=None, **kw):
                exp.log({k: v for k, v in (logs or {}).items()
                         if k not in ("epoch", "total_flos") and _to_number(v) is not None},
                        step=int(state.global_step))
        return _LoomCallback()

    def lightning_logger(self):
        """PyTorch Lightning：``Trainer(logger=exp.lightning_logger())``。"""
        try:
            from lightning.pytorch.loggers.logger import Logger
        except ImportError:
            from pytorch_lightning.loggers.logger import Logger
        exp = self

        class _LoomLogger(Logger):
            @property
            def name(self):
                return "loom"

            @property
            def version(self):
                return exp.exp_id or "0"

            def log_hyperparams(self, params, *a, **kw):
                return None

            def log_metrics(self, metrics, step=None):
                exp.log({k: v for k, v in metrics.items() if k != "epoch"}, step=step)
        return _LoomLogger()

    def keras_callback(self):
        """Keras：``model.fit(..., callbacks=[exp.keras_callback()])``，每个 epoch 上报 logs。"""
        try:
            from tensorflow import keras
        except ImportError:
            import keras
        exp = self

        class _LoomKeras(keras.callbacks.Callback):
            def on_epoch_end(self, epoch, logs=None):
                exp.log(dict(logs or {}), step=epoch)
        return _LoomKeras()

    def xgb_callback(self):
        """XGBoost：``xgb.train(..., callbacks=[exp.xgb_callback()])``，每轮上报评估指标。"""
        import xgboost as xgb
        exp = self
        exp.declare_fast_loop()

        class _LoomXgb(xgb.callback.TrainingCallback):
            def after_iteration(self, model, epoch, evals_log):
                vals = {}
                for data, metrics in (evals_log or {}).items():
                    for metric, series in metrics.items():
                        if series:
                            last = series[-1]
                            vals[f"{data}_{metric}"] = last[0] if isinstance(last, tuple) else last
                exp.log(vals, step=epoch)
                return False
        return _LoomXgb()

    def lgb_callback(self):
        """LightGBM：``lgb.train(..., callbacks=[exp.lgb_callback()])``。"""
        exp = self
        exp.declare_fast_loop()

        def _callback(env):
            exp.log({f"{d}_{m}": v for d, m, v, *_ in (env.evaluation_result_list or [])},
                    step=env.iteration)
        _callback.order = 30
        return _callback

    # ══════════════════════════════════════════════
    #  上报 API — 键值指标（stat 大牌 / gauge 进度环）
    # ══════════════════════════════════════════════

    def log_scalar(self, name, value):
        """记录键值指标（同名覆盖）。stat / gauge 图从这里取数。"""
        self._stat_scalars.add(name)
        self._ensure_stat_chart(name)
        self._enqueue({"type": "scalar", "name": name, "value": value})

    def log_scalars(self, scalars):
        """批量记录键值指标。scalars = {name: value}。"""
        for k, v in (scalars or {}).items():
            self.log_scalar(k, v)

    # ══════════════════════════════════════════════
    #  上报 API — 结构化数据（bar / table / pie / heatmap / histogram / gallery / markdown）
    # ══════════════════════════════════════════════

    def log_row(self, chart_id, row, key=None):
        """写入一行结构化数据（bar 分组 / table 行 / pie 扇区）。

        key 非空时同 key 幂等覆盖 —— "消融变体 A 又跑了一版"应该更新那一行，
        而不是追加成两行。建议用分组名/变体名作 key。
        """
        self._stat_rows.add(chart_id)
        self._ensure_record_chart(chart_id, "row")
        self._enqueue({"type": "record", "kind": "row", "chart_id": chart_id,
                       "key": key or "", "payload": row or {}})

    def log_rows(self, chart_id, rows, key_field=None):
        """批量写入多行。key_field 指定用哪个字段做幂等键。"""
        for r in (rows or []):
            k = str(r.get(key_field)) if (key_field and isinstance(r, dict)) else ""
            self.log_row(chart_id, r, key=k)

    def log_matrix(self, chart_id, data, x_labels=None, y_labels=None,
                   key="matrix"):
        """写入矩阵数据（heatmap / 混淆矩阵）。data 是二维数组。

        默认 key="matrix" 即幂等覆盖 —— 混淆矩阵每次评估都是全量重算，
        追加历史版本没意义（要看历史请用不同 chart_id）。
        """
        self._ensure_record_chart(chart_id, "matrix")
        self._enqueue({"type": "record", "kind": "matrix", "chart_id": chart_id,
                       "key": key,
                       "payload": {"data": data, "x_labels": x_labels or [],
                                   "y_labels": y_labels or []}})

    def log_histogram(self, chart_id, values=None, bins=20, counts=None,
                      edges=None, key="hist"):
        """写入分布数据（histogram 图）。

        两种传法：
          · values + bins  —— 传原始数组，前端分箱
          · counts + edges —— 传已分箱结果（大数据量时在实验侧先分箱，
                              避免把百万级原始数组塞进 HTTP）
        """
        payload = {"bins": bins}
        if counts is not None:
            payload["counts"] = counts
            payload["edges"] = edges or []
        else:
            payload["values"] = list(values or [])
        self._ensure_record_chart(chart_id, "histogram")
        self._enqueue({"type": "record", "kind": "histogram",
                       "chart_id": chart_id, "key": key, "payload": payload})

    def log_image(self, chart_id, url=None, path=None, caption="", key=None):
        """写入图片（gallery 图）。url 是可访问地址；path 是产物路径
        （需前端/服务端能解析，例如 CFS 共享路径）。"""
        self._ensure_record_chart(chart_id, "image")
        self._enqueue({"type": "record", "kind": "image", "chart_id": chart_id,
                       "key": key or "",
                       "payload": {"url": url or "", "path": path or "",
                                   "caption": caption}})

    def log_artifact(self, chart_id, path, label="", kind="file", key=None):
        """写入产物文件引用（gallery 图的 file 模式）。"""
        self._ensure_record_chart(chart_id, "artifact")
        self._enqueue({"type": "record", "kind": "artifact",
                       "chart_id": chart_id, "key": key or "",
                       "payload": {"path": path, "label": label or path,
                                   "file_kind": kind}})

    def log_markdown(self, chart_id, text, key="md", append=False):
        """写入 Markdown 文本（markdown 面板）。

        append=True 时用递增 key 追加成多段（实验笔记逐步累积）；
        默认 key 固定即整体覆盖。
        """
        k = "" if append else key
        self._ensure_record_chart(chart_id, "markdown")
        self._enqueue({"type": "record", "kind": "markdown",
                       "chart_id": chart_id, "key": k,
                       "payload": {"text": text}})

    # ══════════════════════════════════════════════
    #  上报 API — 进度 / 里程碑 / 状态
    # ══════════════════════════════════════════════

    def error(self, message):
        self._enqueue({"type": "log", "level": "error", "message": str(message)})

    def set_progress(self, progress, action=None, step=None):
        """显式设置总进度 0-100（优先级最高，覆盖里程碑推算）。"""
        self._manual_progress = True
        ev = {"type": "progress", "progress": progress, "action": action}
        if step is not None:
            ev["step"] = step
        self._enqueue(ev)

    def milestone(self, name, status="done", milestone_id=None, message=None,
                  metrics=None, progress=None, action=None, flush=True):
        """上报里程碑。

        status: pending | running | done | skipped | failed（默认 done）
        metrics: 该里程碑的关键指标 {name: value}，同时落 scalars 供 stat 展示
        message: 值得留档的一句话（会进日志流）
        action:  此刻在干什么（覆盖式，只更新状态卡，不进日志）
        计划外的里程碑名会自动追加到时间线末尾。
        """
        self._enqueue({
            "type": "milestone", "milestone_id": milestone_id, "name": name,
            "status": status, "message": message, "metrics": metrics or {},
            "progress": progress, "action": action,
        }, flush_now=flush)

    def stage_begin(self, name, message=None):
        """标记里程碑开始（status=running）。"""
        self._cur_stage = name
        self._stat_stages.add(name)
        if name not in self._milestone_names():
            self.milestones.append(name)
        self.milestone(name, status="running",
                       message=message or ('开始：' + str(name)))

    def stage_progress(self, progress, action=None):
        """更新**当前** stage 的子进度（前端第二层进度条）。

        高频调用安全：走 action 而非 message，不会往日志流里塞行；
        且不触发 flush，随 60s 批量窗口一起推。
        """
        if not self._cur_stage:
            return self.set_progress(progress, action)
        self.milestone(self._cur_stage, status="running", progress=progress,
                       action=action, flush=False)

    def stage_end(self, name=None, status="done", message=None, metrics=None):
        """标记里程碑结束。"""
        nm = name or self._cur_stage
        if not nm:
            return
        self.milestone(nm, status=status,
                       message=message or ('完成：' + str(nm)),
                       metrics=metrics)
        if nm == self._cur_stage:
            self._cur_stage = None

    def add_chart(self, chart):
        """运行中动态追加/覆盖一个图表面板（同 id 覆盖）。

        实验跑到一半发现"这个维度也该画出来"是常态，不必在注册时想全。
        新图声明后，此前"无 line 承载"警告若已被新图接住会自动撤销。
        """
        self._enqueue({"type": "chart", "charts": [chart]}, flush_now=True)
        # 同步更新本地声明：自检（_declared_line_series）读 self.charts，
        # 不同步则 add_chart 后 log 新指标仍会误报"无承载"
        try:
            cid = chart.get("id")
            if cid:
                kept = [c for c in self.charts
                        if not (isinstance(c, dict) and c.get("id") == cid)]
                kept.append(chart)
                self.charts = kept
            else:
                self.charts = list(self.charts) + [chart]
        except Exception:
            pass

    def add_charts(self, charts):
        self._enqueue({"type": "chart", "charts": list(charts or [])},
                      flush_now=True)
        try:
            for c in (charts or []):
                cid = c.get("id") if isinstance(c, dict) else None
                if cid:
                    kept = [x for x in self.charts
                            if not (isinstance(x, dict) and x.get("id") == cid)]
                    kept.append(c)
                    self.charts = kept
                else:
                    self.charts = list(self.charts) + [c]
        except Exception:
            pass

    def start(self, message=None):
        """显式标记开跑（一般不必调 —— 首次上报会自动转 running）。"""
        self._enqueue({"type": "state", "action": "start", "message": message},
                      flush_now=True)

    def pause(self, message=None):
        """暂停实验。前端显示 paused 状态。"""
        self._enqueue({"type": "state", "action": "pause", "message": message},
                      flush_now=True)

    def resume(self, message=None):
        self._enqueue({"type": "state", "action": "resume", "message": message},
                      flush_now=True)

    # ══════════════════════════════════════════════
    #  检查点 / 保存后暂停
    # ══════════════════════════════════════════════

    def on_checkpoint(self, fn):
        """声明本实验支持「保存后暂停」，并登记保存检查点的回调。

        用户在平台上点「保存后暂停」后，SDK 会在下一次 log_metric / log 调用处
        （训练线程里的安全点）执行 `fn(dir)`：把恢复训练所需的状态写进 `dir`，
        可返回实际保存的路径（省略则用 `dir`）。回调返回后 SDK 上报检查点并以
        退出码 0 结束进程，GPU 随之释放。之后「继续」会重新运行同一条命令，
        用 `exp.resume_path()` 取回这个路径。

        没有调用过本方法的实验不可暂停（平台上按钮置灰）。
        """
        self._checkpoint_cb = fn
        self._enqueue({"type": "checkpoint", "action": "capable"}, flush_now=True)
        if self._control_thread is None:
            self._control_thread = threading.Thread(
                target=self._control_loop, daemon=True, name="exp-sdk-control")
            self._control_thread.start()

    def checkpoint_requested(self):
        """平台是否已请求保存检查点。不用回调、想自己控制保存时机时在训练循环里查它，
        保存完调用 checkpoint_saved(path)。"""
        return self._checkpoint_event.is_set()

    def checkpoint_saved(self, path):
        """上报检查点已保存并结束进程（退出码 0）。实验状态变为「已暂停」。"""
        self._paused_by_platform = True
        self._enqueue({"type": "checkpoint", "action": "saved", "path": str(path)},
                      flush_now=True)
        # 这段话会进作业输出，发起作业的 Agent 会读到：必须说清这不是失败。
        print(f"[exp_sdk] 用户在平台上主动暂停了本实验：检查点已保存到 {path}，进程正常退出。"
              "这不是失败，不要重试或重新运行；用户会在平台上点「继续」恢复。",
              flush=True)
        self.close()
        raise SystemExit(0)

    def resume_path(self):
        """本次运行若是从暂停处「继续」，返回上次检查点的路径；否则返回 None。"""
        return os.environ.get(RESUME_FROM_ENV) or None

    def _handle_control(self, reply):
        control = reply.get("control") if isinstance(reply, dict) else None
        if isinstance(control, dict) and control.get("action") == "checkpoint":
            self._checkpoint_event.set()

    def _control_loop(self):
        while not self._stop.wait(CONTROL_POLL_INTERVAL):
            if self._checkpoint_event.is_set() or not self.exp_id:
                continue
            try:
                status, body = self._http(
                    "POST", f"/api/v2/exp/{self.exp_id}/batch", {"events": []})
                if status in (200, 201):
                    self._handle_control(json.loads(body) or {})
            except Exception:
                pass   # 轮询失败不影响实验，下一轮再试

    def _checkpoint_safe_point(self):
        """训练线程里的安全点：平台请求了检查点且登记了回调，就保存并退出。"""
        if (not self._checkpoint_event.is_set() or self._checkpoint_cb is None
                or self._paused_by_platform or self._closed):
            return
        target = os.path.join(self._cache_dir, ".loom_checkpoint", str(self.exp_id))
        os.makedirs(target, exist_ok=True)
        try:
            saved = self._checkpoint_cb(target) or target
        except Exception as e:
            # 保存失败：不退出、不上报，实验继续跑；平台等待超时后告知用户暂停失败。
            self._checkpoint_event.clear()
            _fail(f"保存检查点失败，实验继续运行: {e}")
            return
        self.checkpoint_saved(saved)

    def finish(self, status="done", message=None, final_metrics=None):
        """结束实验：status = done | failed | cancelled。可不调——进程退出时 SDK 自动收尾。

        收尾前对账（回放式上报、stat 缺值、project_id），问题进汇总的「待办」。
        """
        if self._finished:
            return
        self._finish_events(status, message, final_metrics)
        self.close()

    def _finish_events(self, status, message, final_metrics):
        for check in (lambda: self._self_check(status),
                      lambda: self._self_check_with_final(final_metrics)):
            try:
                check()
            except Exception:
                pass
        self._finished = True
        self._final_status = status
        merged = self._final_metrics_auto()
        merged.update(final_metrics or {})
        headline = self.headline()
        if message and headline:
            message = f"{message}\n{headline}"
        elif not message:
            message = headline or None
        self._enqueue({
            "type": "finish", "status": status, "message": message,
            "final_metrics": merged,
        })

    # ══════════════════════════════════════════════
    #  自检（finish 时对账）
    # ══════════════════════════════════════════════

    def _declared_line_series(self):
        """所有 line 图声明的 series 名集合（含未声明 series 的空 line，其
        语义是"承载全部指标"，视为覆盖一切）。"""
        series = set()
        has_catch_all = False
        for c in self.charts or []:
            if isinstance(c, dict) and c.get("type") == "line":
                ss = c.get("series") or []
                if ss:
                    series.update(ss)
                else:
                    has_catch_all = True
        return series, has_catch_all

    def _chart_ids(self):
        return {c.get("id") for c in self.charts if isinstance(c, dict)}

    def _milestone_names(self):
        out = []
        for m in self.milestones or []:
            out.append(m if isinstance(m, str) else (m.get("name") if isinstance(m, dict) else ""))
        return out

    def _declare_auto(self, chart):
        """声明一张自动图：本地记账 + 推 chart 事件（服务端同 id 覆盖）。"""
        self._auto_chart_ids.add(chart["id"])
        kept = [c for c in self.charts
                if not (isinstance(c, dict) and c.get("id") == chart["id"])]
        kept.append(chart)
        self.charts = kept
        self._enqueue({"type": "chart", "charts": [chart]})

    def _ensure_metric_chart(self, name):
        series, catch_all = self._declared_line_series()
        if catch_all or name in series:
            return
        loss = _is_loss_like(name)
        cid = AUTO_LOSS_CHART if loss else AUTO_METRIC_CHART
        existing = next((c for c in self.charts
                         if isinstance(c, dict) and c.get("id") == cid), None)
        if existing and cid not in self._auto_chart_ids:
            return   # 调用方自己声明了同 id 的图，尊重之
        names = list((existing or {}).get("series") or []) + [name]
        self._declare_auto({
            "id": cid, "type": "line",
            "title": "Loss / Error" if loss else "指标",
            "series": names,
            "order": 0 if loss else 1,
        })

    def _ensure_stat_chart(self, name):
        for c in self.charts:
            if isinstance(c, dict) and c.get("type") in ("stat", "gauge"):
                mets = c.get("metrics")
                if not mets or any(isinstance(m, dict) and m.get("name") == name
                                   for m in mets):
                    return
        existing = next((c for c in self.charts if isinstance(c, dict)
                         and c.get("id") == AUTO_STAT_CHART), None)
        if existing and AUTO_STAT_CHART not in self._auto_chart_ids:
            return
        mets = list((existing or {}).get("metrics") or []) + [{"name": name}]
        self._declare_auto({"id": AUTO_STAT_CHART, "type": "stat",
                            "title": "关键指标", "metrics": mets, "order": 2})

    def _ensure_record_chart(self, chart_id, kind):
        if not chart_id or chart_id in self._chart_ids():
            return
        ctype = _RECORD_CHART_TYPE.get(kind, "table")
        self._declare_auto({"id": chart_id, "type": ctype, "title": chart_id,
                            "order": 10 + len(self._auto_chart_ids)})

    def _self_check(self, finish_status):
        """收尾对账：只留 SDK 无法自动修复、需要 agent 改代码的问题。"""
        warnings = []
        # 回放式上报：一个指标的全部点在极短窗口内集中上报且训练期间零推送
        # （训练结束后 for 循环回放整条曲线）—— 训练期间看板无曲线。
        # 三信号叠加防误报：跨度 < 2s、step 有重复、全程无网络推送。
        for name, cnt in self._stat_metrics.items():
            if self._replay_exempt or name in self._replay_whitelisted:
                continue
            t0 = self._stat_metric_first_ts.get(name)
            t1 = self._stat_metric_last_ts.get(name)
            if t0 is None or t1 is None or cnt < 20 or (t1 - t0) >= 2.0:
                continue
            if len(self._stat_metric_steps.get(name) or ()) >= cnt:
                continue
            if self._stat_flushes > 0:
                continue
            warnings.append(
                f"指标 '{name}' 的 {cnt} 个点在 {(t1-t0):.1f}s 内集中上报（疑似训练后回放），"
                f"训练期间用户看不到曲线。修法：把 log_metric 移进训练循环体，每个 epoch/step 调一次")
            break
        if not self.project_id:
            warnings.append(
                "没拿到 project_id：实验不在项目「实验」列表里。"
                "修法：构造时传 project_id=<项目id>（见本轮 prompt 的 <session_context>）")
        for w in warnings:
            _warn_nice(w)
        self._todos.extend(warnings)
        return warnings

    def _self_check_with_final(self, final_metrics):
        """显式声明了 stat 指标却从未上报值 → 大牌永远是 '—'。"""
        declared = set()
        for c in self.charts or []:
            if (isinstance(c, dict) and c.get("type") == "stat"
                    and c.get("id") not in self._auto_chart_ids):
                for m in c.get("metrics") or []:
                    if isinstance(m, dict) and m.get("name"):
                        declared.add(m["name"])
        supplied = set((final_metrics or {}).keys()) | self._stat_scalars
        still = sorted(declared - supplied)
        if still:
            w = (f"stat 卡声明了 {still} 但没有上报值，看板显示 '—'。"
                 "修法：exp.log_scalar(name, value) 或 finish(final_metrics={...})")
            _warn_nice(w)
            self._todos.append(w)

    # ══════════════════════════════════════════════
    #  上下文管理器
    # ══════════════════════════════════════════════

    def __enter__(self):
        self.ensure_registered()
        self.start()
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            self.finish("done")
        else:
            self.error(f"{exc_type.__name__}: {exc}")
            status = "cancelled" if exc_type is KeyboardInterrupt else "failed"
            self.finish(status, message=_failure_message(exc, tb))
        return False    # 不吞异常

    def stage(self, name, metrics_on_exit=None):
        """with exp.stage("特征构建"): ...  自动 running → done/failed。"""
        return _Stage(self, name, metrics_on_exit)


class _Stage:
    def __init__(self, exp, name, metrics_on_exit=None):
        self.exp = exp
        self.name = name
        self._metrics = metrics_on_exit

    def __enter__(self):
        # message 里带上里程碑名：日志行是 "[里程碑] 开始：特征构建"，
        # 而不是光秃秃一个"开始"——后者在日志流里完全看不出说的是哪一步。
        self.exp.stage_begin(self.name, message='开始：' + self.name)
        return self.exp

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            self.exp.stage_end(self.name, status="done",
                               message='完成：' + self.name,
                               metrics=self._metrics)
        else:
            self.exp.stage_end(self.name, status="failed",
                               message='失败：' + self.name +
                                       ' — ' + exc_type.__name__ + ': ' + str(exc))
        return False


# ══════════════════════════════════════════════
#  进程退出钩子：记录退出原因，供自动收尾判定 failed / cancelled / done
# ══════════════════════════════════════════════

_LIVE = []                 # 尚未 close 的实验
_EXIT_STATE = {"exc": None, "tb": None, "code": None, "signal": None}
_HOOKS_INSTALLED = False
_OWNER_PID = None


def _install_exit_hooks():
    """装一次：未捕获异常、sys.exit 退出码、SIGTERM。atexit 时统一收尾。"""
    global _HOOKS_INSTALLED, _OWNER_PID
    if _HOOKS_INSTALLED:
        return
    _HOOKS_INSTALLED = True
    _OWNER_PID = os.getpid()

    prev_hook = sys.excepthook

    def _excepthook(exc_type, exc, tb):
        _EXIT_STATE["exc"] = exc
        _EXIT_STATE["tb"] = tb
        prev_hook(exc_type, exc, tb)
    sys.excepthook = _excepthook

    real_exit = sys.exit

    def _exit(code=0):
        _EXIT_STATE["code"] = code if isinstance(code, int) else (0 if code is None else 1)
        real_exit(code)
    sys.exit = _exit

    try:
        import signal
        if threading.current_thread() is threading.main_thread():
            prev_term = signal.getsignal(signal.SIGTERM)

            def _on_term(signum, frame):
                if os.getpid() != _OWNER_PID:
                    os._exit(128 + signum)
                _EXIT_STATE["signal"] = "SIGTERM"
                _close_all()
                if callable(prev_term) and prev_term not in (signal.SIG_IGN, signal.SIG_DFL):
                    prev_term(signum, frame)
                else:
                    os._exit(128 + signum)
            signal.signal(signal.SIGTERM, _on_term)
    except Exception:
        pass
    atexit.register(_close_all)


def _close_all():
    if os.getpid() != _OWNER_PID:
        return
    for exp in list(_LIVE):
        try:
            exp.close()
        except Exception:
            pass


# ══════════════════════════════════════════════
#  零改代码接入：python -m exp_sdk run [--name N] [--metrics a,b] -- <命令>
#  子进程输出原样透传，同时从日志里解析指标上报。脚本自己用了 SDK 时不重复上报。
# ══════════════════════════════════════════════

_NUM = r"[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?"
_KEY = r"[A-Za-z_][\w./@-]{0,48}"
_KV_PAIR = re.compile(
    r"(?<![\w./@-])(" + _KEY + r")(?:\s*[:=]\s*|\s+)(" + _NUM + r")(?![\w.])")
_DICT_PAIR = re.compile(r"['\"](" + _KEY + r")['\"]\s*:\s*(?:tensor\()?(" + _NUM + r")")
_STEP_FRAC = re.compile(
    r"\b(epoch|ep|step|iter|iteration|round|batch)\s*[:=#]?\s*\[?\s*(\d+)\s*(?:/|of)\s*(\d+)",
    re.IGNORECASE)
_STEP_KEYS = {"epoch", "ep", "step", "global_step", "iter", "iteration", "it", "round", "batch",
              "n_iter", "trial"}
_TQDM_TAIL = re.compile(r"\|\s*(\d+)/(\d+)\s*\[[^\]]*\](.*)$")
_SPLIT_PREFIX = re.compile(r"\b(train|training|val|valid|validation|test|eval|dev|avg|mean|best)"
                           r"\s+([A-Za-z][\w@]*)(?=\s*[:=]?\s*" + _NUM + r")", re.IGNORECASE)
_TQDM_KV = re.compile(r"(" + _KEY + r")=(" + _NUM + r")")
# 明显不是训练指标的数值（时间、资源、计数、版本），默认不上报
_NOISE_KEYS = re.compile(
    r"^(time|elapsed|eta|sec|secs|seconds|s|ms|min|it|its|it/s|s/it|samples/s|tokens/s|"
    r"pid|port|rank|local_rank|world_size|gpu|cuda|device|mem|memory|max_mem|"
    r"allocated|reserved|v|version|python|year|size|len|length|num_workers|workers|"
    r"seed|dim|hidden|layers|heads|warmup|total|count|n|id|line|"
    r"\d.*)$", re.IGNORECASE)
_METRIC_WORDS = (
    "loss|nll|err|error|acc|accuracy|auc|auroc|aupr|f1|precision|prec|recall|ndcg|map|mrr|hit|hr|"
    "bleu|rouge|ppl|perplexity|mse|mae|rmse|mape|r2|score|reward|return|kl|entropy|lr|"
    "learning_rate|grad|grad_norm|gnorm|iou|miou|dice|psnr|ssim|fid|wer|cer|logloss|gini|ks|corr")
# 下划线、点、横杠、@ 分词后整词命中才算指标：top1_acc / recall@10 / eval_loss 命中，
# items / system / power / confidence / tasks 不命中。
_METRIC_HINTS = re.compile(
    r"(?:^|[_./@-])(?:" + _METRIC_WORDS + r"|top\d+|[a-z]*loss|[a-z]*acc)(?:$|[_./@-]|\d)",
    re.IGNORECASE)


def _canon(name):
    return re.sub(r"[^0-9a-zA-Z@./_-]+", "_", name.strip()).strip("_").lower()


class LogMetricParser:
    """从训练日志一行里解析 (step, {metric: value})。

    覆盖：``key=value`` / ``key: value`` / ``Key Value`` / Python dict 打印 /
    tqdm 进度条后缀（``| 30/100 [..., loss=0.3]``）/ ``Epoch 3/10`` / Keras
    ``loss: 0.1 - acc: 0.9`` / HF Trainer ``{'loss': 0.5, 'epoch': 1.0}`` /
    XGBoost ``[3]\\tvalidation_0-auc:0.8`` / LightGBM ``[10]\\tvalid_0's auc: 0.8``。

    step 规则：日志里有就用；``Epoch 2/10 Step 30/500`` 换算成全局步；tqdm 每轮
    重新计数时累加；完全没有 step 的行按每个指标自己的出现次数递增。
    名字像指标（loss/acc/auc …）才上报；``allow`` 非空时只认白名单里的名字。
    """

    FINE_KEYS = {"step", "global_step", "iter", "iteration", "it", "n_iter", "batch"}

    def __init__(self, allow=None):
        self.allow = {_canon(a) for a in (allow or []) if a.strip()}
        self.step = None
        self.total = None
        self.total_invalid = False   # tqdm 每轮重置：单轮 total 不代表总步数
        self._next = {}              # metric -> 下一个自动 step
        self._bar_offset = 0
        self._bar_last = 0

    def _keep(self, name):
        if self.allow:
            return name in self.allow
        if name in _STEP_KEYS or _NOISE_KEYS.match(name):
            return False
        return bool(_METRIC_HINTS.search(name))

    def _frac_step(self, line):
        fracs = [(m.group(1).lower(), int(m.group(2)), int(m.group(3)))
                 for m in _STEP_FRAC.finditer(line)]
        if not fracs:
            return None
        coarse = next((f for f in fracs if f[0] in ("epoch", "ep", "round")), None)
        fine = next((f for f in fracs if f[0] not in ("epoch", "ep", "round")), None)
        if coarse and fine:
            self.total = coarse[2] * fine[2]
            return (coarse[1] - 1) * fine[2] + fine[1]
        kind = coarse or fine
        self.total = kind[2]
        return kind[1]

    def _bar_step(self, count, total):
        if count < self._bar_last:      # 新一轮进度条
            self._bar_offset += self._bar_last
            self.total_invalid = True
            self.total = None
        self._bar_last = count
        if not self.total_invalid:
            self.total = self.total or total
        return self._bar_offset + count

    def parse(self, line):
        line = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", line).strip()
        if not line or line.startswith("[exp_sdk]") or "Traceback" in line:
            return None, {}
        step = self._frac_step(line)
        is_dict = False
        tq = _TQDM_TAIL.search(line)
        if tq:
            # tqdm 条：只取后缀里的 key=value；Epoch N/M 前缀优先于单轮计数
            if step is None:
                step = self._bar_step(int(tq.group(1)), int(tq.group(2)))
            pairs = _TQDM_KV.findall(line[line.rfind("|"):])
        else:
            m = re.match(r"^\[(\d+)\]\s", line)           # xgboost / lightgbm 轮次
            if m and step is None:
                step = int(m.group(1))
            if m:                                            # validation_0-auc / valid_0's auc
                line = re.sub(r"(\w)-(\w)", r"\1_\2", line.replace("'s ", "_"))
            # 「Train Loss: 0.2」「Val F1 0.8」这类带数据集前缀的两词名合成一个
            line = _SPLIT_PREFIX.sub(lambda mm: mm.group(1) + "_" + mm.group(2), line)
            pairs = _DICT_PAIR.findall(line)
            is_dict = bool(pairs)
            pairs = pairs or _KV_PAIR.findall(line)
        values = {}
        fine_step = None
        for raw_key, raw_val in pairs:
            name = _canon(raw_key)
            try:
                val = float(raw_val)
            except ValueError:
                continue
            if name in _STEP_KEYS:
                if val == int(val) and val >= 0:
                    if name in self.FINE_KEYS:
                        fine_step = int(val)
                    elif step is None and not is_dict:   # HF 的 epoch 常是小数，不当 step
                        step = int(val)
                continue
            if self._keep(name) and name not in values:
                values[name] = val
        if fine_step is not None and not tq:
            step = fine_step
        if not values:
            if step is not None:
                self.step = step
            return None, {}
        if step is None:
            # 没有 step 的行：先沿用上一行给出的 step（Epoch 3 之后的 val_loss=…），
            # 该指标在这一步已上报过时按该指标自身递增。
            step = self.step if self.step is not None else 0
            step = max([step] + [self._next.get(k, 0) for k in values])
        else:
            self.step = step
        for k in values:
            self._next[k] = step + 1
        return step, values


def _run_wrapped(argv):
    """`python -m exp_sdk run [--name N] [--metrics a,b] -- cmd ...` 的实现。"""
    import argparse
    import signal
    import subprocess
    ap = argparse.ArgumentParser(prog="python -m exp_sdk run",
                                 description="运行命令并把日志里的训练指标上报到 loom 实验看板")
    ap.add_argument("--name", default=None, help="实验名（默认：脚本名 + 关键超参）")
    ap.add_argument("--metrics", default="", help="只上报这些指标（逗号分隔，默认自动识别）")
    ap.add_argument("cmd", nargs=argparse.REMAINDER, help="-- 之后的命令")
    args = ap.parse_args(argv)
    cmd = args.cmd[1:] if args.cmd and args.cmd[0] == "--" else args.cmd
    if not cmd:
        ap.error("缺少要运行的命令：python -m exp_sdk run -- python train.py ...")
    exp = Experiment(args.name, config={"__argv__": cmd})
    parser = LogMetricParser(allow=args.metrics.split(","))
    exp.declare_fast_loop()          # 日志是实时流入的，不是训练后回放
    seen = {}                        # metric -> 已上报的 step（tqdm 同一步刷新多次只报一次）
    env = dict(os.environ, LOOM_EXP_WRAPPED_ID=exp.exp_id or "",
               LOOM_EXP_WRAPPED_TOKEN=exp.token or "", PYTHONUNBUFFERED="1")
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                            bufsize=1, text=True, errors="replace")
    signal.signal(signal.SIGTERM, lambda *_: proc.terminate())
    child_reports = False
    tail = []
    for line in proc.stdout:
        # 子进程的 SDK 行回到 stderr：平台只从 stderr 保留和提取这些提示
        out = sys.stderr if line.startswith("[exp_sdk]") else sys.stdout
        out.write(line)
        out.flush()
        tail = (tail + [line.rstrip()])[-20:]
        if line.startswith("[exp_sdk]"):
            # 脚本自己接了 SDK（沿用同一个实验）：以脚本上报为准，包装器不再解析日志
            child_reports = child_reports or "沿用 exp_sdk run 的实验" in line
            continue
        if child_reports:
            continue
        for seg in line.split("\r"):
            step, values = parser.parse(seg)
            fresh = {k: v for k, v in values.items() if seen.get(k) != step}
            if fresh:
                if parser.total_invalid:
                    exp.total_steps = 0
                elif parser.total and not exp.total_steps:
                    exp.total_steps = parser.total
                seen.update({k: step for k in fresh})
                exp.log(fresh, step=step)
    code = proc.wait()
    if child_reports:
        # 收尾与汇总已由脚本里的 SDK 完成；包装器只补「进程被杀、SDK 没来得及收尾」的情况
        if code != 0 and not any("实验上报汇总" in l for l in tail):
            exp.finish("failed", message=f"命令退出码 {code}")
        exp._finished = True
        exp._summary_printed = True
        exp.close()
        return code
    if code in (-signal.SIGTERM, -signal.SIGINT):
        exp.finish("cancelled", message=f"命令被信号 {-code} 终止")
    elif code != 0:
        _EXIT_STATE["code"] = code
        msg = f"命令退出码 {code}"
        last = [l for l in tail if l.strip()][-5:]
        if last:
            msg += "\n" + "\n".join(last)
        exp.finish("failed", message=msg)
    elif not exp._stat_metrics and not child_reports:
        exp._todos.append("日志里没有识别到指标：用 --metrics loss,auc 指定名字，"
                          "或在训练循环里 print(f\"loss={loss}\")")
    exp.close()
    return code


def _main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "run":
        return _run_wrapped(argv[1:])
    print("用法：python -m exp_sdk run [--name 实验名] [--metrics loss,auc] -- python train.py ...",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(_main())

