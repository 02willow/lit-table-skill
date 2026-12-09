import json,random,hashlib
rows={json.loads(l)['tabid']:json.loads(l) for l in open('tables.jsonl')}
m=json.load(open('s2map.json'))['map']; ver=json.load(open('arxiv_verified.json')); sp=json.load(open('split.json'))
rng=random.Random(20261125)
open_t=["I'm writing the related-work section of my course project report. Can you make a comparison table of these {n} papers: {ids}? The topic is roughly: \"{cap}\". Pick the comparison columns you think matter most (3-6 columns).",
"帮我做一张这{n}篇论文的对比表，用在我课程报告的 related work 里：{ids}。主题大概是“{cap}”。比较维度你来定，3–6 列就行。",
"Can you put together a literature table comparing {ids}? I want to understand how they differ w.r.t. \"{cap}\". Choose sensible columns."]
spec_t=["I need a comparison table of these {n} papers for my report: {ids}. Please use these columns: {cols}. Topic: \"{cap}\".",
"帮我把这{n}篇论文做成对比表：{ids}。列请用：{cols}。主题：“{cap}”。",
"Make a related-work comparison table for {ids} with the columns {cols}. Context: \"{cap}\"."]
for split,key,prefix in [('heldout','held_out','H'),('dev','dev','D')]:
  for i,t in enumerate(sp[key]):
    r=rows[t]; tid=f"{prefix}{i+1:02d}"
    papers=[]
    for b in sorted(r['row_bib_map'],key=lambda b:b['row']):
        a=m[str(b['corpus_id'])][0]; papers.append({'arxiv_id':a,'title':ver[a]['title'],'authors':ver[a]['authors'],'published':ver[a]['published'],'s2_corpus_id':b['corpus_id']})
    cap=' '.join(r['caption'].split())[:160]
    mode='specified' if i%2==1 else 'open'
    tpl=rng.choice(spec_t if mode=='specified' else open_t)
    ids=', '.join('arXiv:'+p['arxiv_id'] for p in papers); cols=list(r['table'].keys())
    req=tpl.format(n=len(papers),ids=ids,cap=cap,cols='; '.join(cols))
    task={'task_id':tid,'split':split,'aspect_mode':mode,'request':req,'papers':[{'arxiv_id':p['arxiv_id']} for p in papers],
          'expected_aspects':cols,'n_papers':len(papers),'source':{'dataset':'blnewman/arxivDIGESTables','tabid':t,'source_paper_arxiv':r['arxiv_id']}}
    json.dump(task,open(f'out/tasks/{split}/{tid}.json','w'),ensure_ascii=False,indent=1)
    gold={'task_id':tid,'tabid':t,'caption':r['caption'],'table':r['table'],'row_papers':papers,'in_text_ref':r['in_text_ref']}
    json.dump(gold,open(f'out/gold/{tid}.gold.json','w'),ensure_ascii=False,indent=1)
