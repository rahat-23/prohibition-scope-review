"""Evaluate a new single-clause reviewer on the crossed RFC contrasts."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from score import C,I,S,F,ROOT,check,js,table,summarize,aggregate

def evaluate(path):
    check()
    keys={r['id']:r for r in table(ROOT/'key.csv')}
    data=js(path)
    ans={}
    for row in data:
        item=row['id']
        if item not in keys or item in ans:raise ValueError('Unknown or repeated item '+str(item))
        value=row['verdict']
        if value not in (C,I,S,'INVALID','ABSTAIN'):raise ValueError('Expected a single-clause response for '+item)
        ans[item]=value
    expected={item for item,z in keys.items() if z['wording']=='paraphrase'}
    if set(ans) not in (expected,set(keys)):
        raise ValueError('Supply either the 108 paraphrase trials or all 216 trials without omissions')
    trials=defaultdict(dict)
    for i,label in ans.items():
        r=keys[i]
        trials[(r['wording'],r['pair'],r['anchor'])][r['kind']]=label
    results=defaultdict(list)
    for (w,pair,anchor),labels in sorted(trials.items()):
        a,b,d=map(labels.get,('own','cross','positive'))
        matching=aggregate(d,a)
        compatible=aggregate(d,b)
        good=a==C and b==I
        passed=(d,matching,compatible)==(S,F,S)
        results[w].append(dict(pair=pair,anchor=anchor,own=a,cross=b,positive=d,
                         both=int(good),matching_verdict=matching,compatible_verdict=compatible,
                         triple=int(passed)))
    report={}
    for w,rows in results.items():
        z=summarize(rows)
        z['all_three_clause_labels']=sum(r['both'] and r['positive']==S for r in rows)
        z['triple_with_wrong_support']=sum(r['triple'] and r['cross']==S for r in rows)
        z['false_conflict_reversed_signs']=sum(r['positive']==C and r['cross']==S for r in rows)
        z['false_conflict_wrong_objection']=sum(r['positive']==S and r['cross']==C for r in rows)
        assert z['all_three_clause_labels']+z['triple_with_wrong_support']==z['triples']
        assert z['false_conflict_reversed_signs']+z['false_conflict_wrong_objection']==z['false_conflict']
        report[w]=dict(summary=z,items=rows)
    return report
if __name__=='__main__':
    if not __debug__: raise RuntimeError('Run without -O')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('predictions',type=Path)
    p.add_argument('--save',type=Path,help='Write details to a new JSON file')
    p.add_argument('--check',choices=['qwen','nli'],help='Compare with a release score table')
    a=p.parse_args()
    report=evaluate(a.predictions)
    for w,z in report.items():
        if a.check:
            base=next(row for row in table(ROOT/'results/scores.csv') if row['method']==a.check and row['wording']==w)
            assert all(str(z['summary'][k])==v for k,v in base.items() if k not in ('method','wording'))
            original=[row for row in table(ROOT/'results/decisions.csv') if row['method']==a.check and row['wording']==w]
            assert {x['anchor'] for x in original}=={x['anchor'] for x in z['items']}
            for row in z['items']:
                ref=next(x for x in original if x['anchor']==row['anchor'])
                assert all(ref[k]==str(v) for k,v in row.items())
        print(w, json.dumps(z['summary'],ensure_ascii=False,sort_keys=True))
    if a.save:
        with a.save.open('x',encoding='utf-8') as f:json.dump(report,f,indent=2)

