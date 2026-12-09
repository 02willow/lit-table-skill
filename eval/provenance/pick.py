import json,urllib.request,time,re,sys,xml.etree.ElementTree as ET
rows={json.loads(l)['tabid']:json.loads(l) for l in open('tables.jsonl')}
S=json.load(open('s2map.json')); m=S['map']; order=json.load(open('full_order.json'))
# arXiv verification
allids=sorted({m[str(b['corpus_id'])][0] for t in order for b in rows[t]['row_bib_map']})
ver={}
ns={'a':'http://www.w3.org/2005/Atom'}
for i in range(0,len(allids),80):
    q=",".join(allids[i:i+80])
    for a in range(4):
        try:
            x=urllib.request.urlopen(f"https://export.arxiv.org/api/query?id_list={q}&max_results=100",timeout=60).read(); break
        except Exception as e: print('retry',e,file=sys.stderr); time.sleep(5)
    root=ET.fromstring(x)
    for e in root.findall('a:entry',ns):
        idurl=e.find('a:id',ns).text; title=e.find('a:title',ns)
        if title is None or 'Error' in (title.text or ''): continue
        aid=re.sub(r'v\d+$','',idurl.split('/abs/')[-1])
        ver[aid]={'title':' '.join(title.text.split()),'authors':[a.find('a:name',ns).text for a in e.findall('a:author',ns)],'published':e.find('a:published',ns).text[:10]}
    time.sleep(3.5)
json.dump(ver,open('arxiv_verified.json','w'),indent=0)
print('verified',len(ver),'of',len(allids),file=sys.stderr)
used_src=set(); used_papers=set(); dev=[]; held=[]
for t in order:
    r=rows[t]; ps=[m[str(b['corpus_id'])][0] for b in r['row_bib_map']]
    if not all(p in ver for p in ps): continue
    if len(set(ps))!=len(ps): continue
    if '{{' in r['caption']: continue
    src=r['arxiv_id'].split('v')[0]
    if src in used_src or used_papers & set(ps): continue
    tgt = held if len(held)<30 else (dev if len(dev)<8 else None)
    if tgt is None: break
    tgt.append(t); used_src.add(src); used_papers|=set(ps)
print(len(held),len(dev),file=sys.stderr)
json.dump({'held_out':held,'dev':dev},open('split.json','w'),indent=1)
