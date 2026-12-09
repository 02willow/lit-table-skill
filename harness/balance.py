"""Query DeepSeek balance and append to runs/COST_LEDGER.md. Never prints the key."""
import sys, json, urllib.request, datetime, common as C
def balance():
    r = urllib.request.Request("https://api.deepseek.com/user/balance",headers={"Authorization":"Bearer "+C.key()})
    return float(json.load(urllib.request.urlopen(r,timeout=30))["balance_infos"][0]["total_balance"])
def ledger(note, est=None):
    b = balance(); t = (datetime.datetime.utcnow()+datetime.timedelta(hours=8)).strftime("%Y-%m-%d %H:%M:%S")
    p = C.REPO/"runs/COST_LEDGER.md"; p.parent.mkdir(exist_ok=True)
    if not p.exists():
        p.write_text("# Experiment costs (CNY)\n\n| Time | Batch | Cumulative spend | Batch usage estimate |\n|---|---|---:|---:|\n", encoding="utf-8")
    with p.open("a", encoding="utf-8") as f:
        estimate = "" if est is None else f"{est:.4f}"
        f.write(f"| {t} | {note} | | {estimate} |\n")
    return b
if __name__=="__main__": print(ledger(" ".join(sys.argv[1:]) or "manual check"))
