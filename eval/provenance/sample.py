import json,random,re,time,urllib.request,sys
SEED=20261125
rows=[json.loads(l) for l in open('tables.jsonl')]
def cells(t): return [v for col in t.values() for vs in col.values() for v in (vs if isinstance(vs,list) else [vs])]
def ok(r):
    n=len(r['row_bib_map']); k=len(r['table'])
    if not (3<=n<=5 and 3<=k<=6): return False
    if any(b['type']!='ref' for b in r['row_bib_map']): return False
    cs=[str(c) for c in cells(r['table'])]
    if not cs: return False
    avg=sum(len(c) for c in cs)/len(cs)
    num=sum(bool(re.fullmatch(r'[\s\d.,%±\-–()]+',c)) for c in cs)/len(cs)
    empty=sum(c.strip() in ('','-','–','N/A','n/a') for c in cs)/len(cs)
    return avg<=60 and num<0.5 and empty<0.3
pool=[r for r in rows if ok(r)]
print('pool',len(pool),file=sys.stderr)
random.Random(SEED).shuffle(pool)
cand=pool[:220]
ids=sorted({b['corpus_id'] for r in cand for b in r['row_bib_map']})
m={}
for i in range(0,len(ids),400):
    body=json.dumps({"ids":[f"CorpusId:{c}" for c in ids[i:i+400]]}).encode()
    for a in range(5):
        try:
            req=urllib.request.Request("https://api.semanticscholar.org/graph/v1/paper/batch?fields=externalIds,title,year",data=body,headers={"Content-Type":"application/json"})
            res=json.load(urllib.request.urlopen(req,timeout=60)); break
        except Exception as e: print('retry',e,file=sys.stderr); time.sleep(5)
    for c,x in zip(ids[i:i+400],res):
        if x and x.get('externalIds',{}).get('ArXiv'): m[c]=(x['externalIds']['ArXiv'],x['title'],x.get('year'))
    time.sleep(2)
json.dump({'pool_size':len(pool),'cand':[r['tabid'] for r in cand],'map':{str(k):v for k,v in m.items()}},open('s2map.json','w'))
full=[r for r in cand if all(b['corpus_id'] in m for b in r['row_bib_map'])]
print('fully arxiv-mapped',len(full),file=sys.stderr)
json.dump([r['tabid'] for r in full],open('full_order.json','w'))
