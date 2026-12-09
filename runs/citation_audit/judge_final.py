import json,os,re,sys,time,html,urllib.request
MODEL="deepseek-v4-pro"; CAP=1.0
P={"hit":0.30,"miss":9.0,"out":27.0}  # CNY/1M, deepseek-v4-pro peak (conservative)
def key():
    for l in open(os.path.expanduser("~/.deepseek_env")):
        m=re.match(r'\s*(?:export\s+)?DEEPSEEK_API_KEY\s*=\s*"?([^"\s]+)"?',l)
        if m: return m.group(1)
    sys.exit("no key")
def get(u):
    r=urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0 (citation audit)"})
    return urllib.request.urlopen(r,timeout=60).read().decode("utf-8","ignore")
def text(h):
    h=re.sub(r"<script.*?</script>|<style.*?</style>","",h,flags=re.S)
    return re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>"," ",h)))
ARX={}
def arx(i):
    if i in ARX: return ARX[i]
    import xml.etree.ElementTree as ET
    ns={"a":"http://www.w3.org/2005/Atom"}
    x=get("https://export.arxiv.org/api/query?id_list="+i+"&max_results=1"); e=ET.fromstring(x).find("a:entry",ns)
    t=" ".join(e.find("a:title",ns).text.split()); a=" ".join(e.find("a:summary",ns).text.split())
    ARX[i]="arXiv:%s - %s. ABSTRACT (verbatim): %s"%(i,t,a); return ARX[i]
WEB={"vercel":"https://vercel.com/blog/agents-md-outperforms-skills-in-our-agent-evals",
 "anthropic":"https://www.anthropic.com/research/equipping-agents-for-the-real-world-with-agent-skills",
 "claudecode":"https://code.claude.com/docs/en/skills"}
KW={"vercel":["56%","100% pass rate","Pass Rate vs Baseline","boosted the pass rate","cost"],
 "anthropic":["organized folders","pre-loads","SKILL.md file must begin","load dynamically","directory containing"],
 "claudecode":["open standard","YAML frontmatter between","description helps Claude"]}
WT={}
def web(k):
    if k in WT: return WT[k]
    t=text(get(WEB[k])); s=re.split(r"(?<=[.!?]) ",t)
    keep=[x for x in s if any(w.lower() in x.lower() for w in KW[k]) and len(x)<700][:14]
    n=len(re.findall(r"cost|cheaper|price",t,re.I))
    WT[k]="SOURCE: %s\nVERBATIM EXCERPTS:\n%s\n(coverage note: the whole page was downloaded; 'cost/cheaper/price' occurs %d times in it)"%(WEB[k],"\n".join(keep),n)
    return WT[k]
SYS=("You are an independent citation auditor for a research paper. You did not write it and have no stake in its claims. "
 "For one citation you get (a) the manuscript sentence(s) that cite a source and (b) verbatim evidence from that source. "
 "Decide whether the source supports the claim as stated. Judge only what the evidence shows; if it is insufficient, say so. "
 "Answer JSON only with keys: verdict (supports|partially_supports|does_not_support|cannot_judge), "
 "attribution (correct|overstated|understated|mismatched|insufficient_evidence), evidence_quote (short verbatim span from the evidence or ''), "
 "explanation (<=60 words), fix (<=40 words; concrete rewording, or 'no change needed').")
def call(p,k):
    b=json.dumps({"model":MODEL,"temperature":0.0,"max_tokens":int(os.environ.get("A9_MAXTOK","900")),"response_format":{"type":"json_object"},
      "messages":[{"role":"system","content":SYS},{"role":"user","content":p}]}).encode()
    r=urllib.request.Request("https://api.deepseek.com/chat/completions",data=b,headers={"Content-Type":"application/json","Authorization":"Bearer "+k})
    for a in range(3):
        try: return json.load(urllib.request.urlopen(r,timeout=180))
        except Exception as e: print("retry",a,type(e).__name__,str(e)[:100],file=sys.stderr); time.sleep(5)
def cny(u):
    hit=u.get("prompt_cache_hit_tokens",0); miss=u.get("prompt_tokens",0)-hit
    return (hit*P["hit"]+miss*P["miss"]+u.get("completion_tokens",0)*P["out"])/1e6
cs=json.load(open("/usr/local/app/a9cite/cases_spec.json"))
only=set(sys.argv[1:])
if only: cs=[c for c in cs if c["id"] in only]; K=key(); tot=0.0; out=[]
for c in cs:
    ev=[]
    for s in c["src"]:
        ev.append(arx(s["arxiv"]) if "arxiv" in s else web(s["web"]))
    ev="\n\n".join(ev)
    p=("CASE %s\nCited source: %s\nManuscript location: %s\n\nMANUSCRIPT SENTENCE(S):\n%s\n\nVERBATIM EVIDENCE:\n%s\n\n"
       "Does the source support the claim? JSON only.")%(c["id"],c["key"],c["where"],c["claim"],ev)
    r=call(p,K)
    if not r: out.append({"case":c["id"],"verdict":"error"}); continue
    u=r.get("usage",{}); tot+=cny(u); t=r["choices"][0]["message"]["content"]
    try: j=json.loads(t)
    except ValueError:
        m=re.search(r"\{.*\}",t,re.S); j=json.loads(m.group(0)) if m else {"verdict":"unparsed","raw":t[:300]}
    j.update(case=c["id"],where=c["where"],key=c["key"],claim=c["claim"],cost_cny=round(cny(u),5),
             usage={x:u.get(x) for x in ("prompt_tokens","prompt_cache_hit_tokens","completion_tokens")},evidence_chars=len(ev))
    out.append(j); print(c["id"],j.get("verdict"),j.get("attribution"),round(tot,4),file=sys.stderr)
    if tot>CAP: print("CAP",tot,file=sys.stderr); break
json.dump({"model":MODEL,"total_cost_cny":round(tot,5),"results":out},open(os.environ.get("A9_OUT","/usr/local/app/a9cite/results2.json"),"w"),indent=1,ensure_ascii=False)
print("TOTAL_CNY",round(tot,5))
