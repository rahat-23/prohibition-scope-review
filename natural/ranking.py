"""Post hoc ranking and absolute threshold check on the negative paraphrase trials.

All input to this calculation consists of archived similarities, logits and IDs.
No language-model calls and no human judgments are made here.
"""
import math
from collections import defaultdict
from pathlib import Path
from build_inputs import table,csvwrite
from score import ROOT,js,check
import sys
def prob(v):
    m=max(v.values())
    return math.exp(v['contradiction']-m)/sum(math.exp(x-m) for x in v.values())
def select(train):
    # Fit one cutpoint on OTHER documents only. Optimize correct individual decisions.
    unique=sorted(set(v for row in train for v in (row['own'],row['cross'])))
    cuts=[0.0]+[(l+r)/2 for l,r in zip(unique,unique[1:])]+[1.000001]
    return max(cuts,key=lambda t:(sum((r['own']>=t)+(r['cross']<t) for r in train),-t))
def run(where):
    check()
    base=table(ROOT/'key.csv')
    sims={r['id']:float(r['similarity']) for r in table(ROOT/'lexical.csv')}
    nli={r['id']:prob(r['logits']) for r in js(ROOT/'nli.jsonl')}
    details=[]; summary=[]
    for score,lookup in [('Jaccard',sims),('NLI contradiction probability',nli)]:
        groups=defaultdict(dict)
        for r in base:
            if r['wording']=='paraphrase' and r['kind']!='positive':
                groups[(r['rfc'],r['anchor'])][r['kind']]=lookup[r['id']]
        data=[dict(metric=score,rfc=d,anchor=a,own=z['own'],cross=z['cross']) for (d,a),z in sorted(groups.items())]
        assert len(data)==36
        for r in data:
            t=select([x for x in data if x['rfc']!=r['rfc']])
            r.update(threshold=t,rank=int(r['own']>r['cross']),keep=int(r['own']>=t),ignore=int(r['cross']<t),
                     both=int(r['own']>=t>r['cross']))
        summary.append(dict(metric=score,n=len(data),**{k:sum(x[k] for x in data) for k in ('rank','keep','ignore','both')}))
        details.extend(data)
    for r in summary:print(r)
    where.mkdir(exist_ok=True,parents=True)
    csvwrite(where/'ranking_check.csv',details); csvwrite(where/'ranking_summary.csv',summary)
if __name__=='__main__':run(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'results')

