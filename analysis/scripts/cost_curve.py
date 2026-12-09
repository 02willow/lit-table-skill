"""Felix read-only: cumulative usage-based cost (CNY, off-peak deepseek-flash price) after the k-th main model request
(path anthropic/v1/messages with tools>0) for every run, k in 5..60; plus per-run totals of miss/hit/out.
Price as harness/common.py PRICE: hit 0.02, miss 1.0, out 4.0 CNY per 1M."""
import json, sys, pathlib
R = pathlib.Path(sys.argv[1])
for tag in sys.argv[2:]:
    for rd in sorted((R / tag).glob("*/*_r*")):
        f = rd / "api.jsonl"
        if not f.exists(): continue
        cum = []; c = 0; miss = hit = out = 0; aux = 0
        for l in open(f):
            x = json.loads(l)
            if x.get("path") != "anthropic/v1/messages": continue
            u = x.get("usage") or {}
            m, h, o = u.get("input_tokens", 0), u.get("cache_read_input_tokens", 0), u.get("output_tokens", 0)
            c += (m * 1.0 + h * 0.02 + o * 4.0) / 1e6; miss += m; hit += h; out += o
            if x.get("tools", 0) > 0: cum.append(round(c, 5))
            else: aux += 1
        print(json.dumps({"tag": tag, "run": rd.parent.name + "/" + rd.name, "n_main": len(cum), "n_aux": aux, "cum_cost": cum,
                          "miss": miss, "hit": hit, "out": out, "total": round(c, 5)}))
