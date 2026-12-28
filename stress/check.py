"""Offline scoring of the conditional test. No external dependencies or model calls."""
from pathlib import Path
from collections import Counter,defaultdict
import hashlib,json,math,re,sys
from generate import generate,inputs,csv_bytes
ROOT=Path(__file__).resolve().parent
sha=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
def verify(value,label):
    if not value:raise ValueError(label)
def bag(s):
    return tuple(sorted(re.findall('[a-z0-9]+',s.lower())))
def main():
    prompts,key=generate()
    for line in (ROOT/"design.sha256").read_text().splitlines():
        digest,name=line.split('  ',1)
        verify(digest==sha(ROOT/name),name)
    verify(inputs(prompts)==(ROOT/'inputs.jsonl').read_bytes(),'inputs')
    verify(csv_bytes(key)==(ROOT/'key.csv').read_bytes(),'state keys')
    path=ROOT/'nli.jsonl'
    meta=json.loads((ROOT/'nli.jsonl.manifest.json').read_text())
    verify(meta['input_sha256']==sha(ROOT/'inputs.jsonl') and meta['output_sha256']==sha(path),'manifest')
    verify(meta['script_sha256']==sha(ROOT/'../natural/infer_nli.py'),'runner')
    preds=[json.loads(s) for s in path.read_text().splitlines()]
    verify([r['id'] for r in preds]==sorted(prompts) and meta['n']==len(preds)==1152,'prediction ids')
    lookup={}
    for pred in preds:
        scores=pred['logits']
        verify(all(math.isfinite(x) for x in scores.values()),'logits')
        label=max(scores,key=scores.get)
        verify(label==pred['nli_label'] and 0<pred['tokens']<=512,'class')
        lookup[pred['id']]={'contradiction':'1','neutral':'0','entailment':'E'}[label]
    rows=[]
    groups=defaultdict(list)
    target={}
    bounds=defaultdict(Counter)
    byset=defaultdict(Counter)
    for r in key:
        actual=r['gold']
        single=''.join(lookup[r[k]] for k in ('A','B'))
        predset=single.replace('E','0')
        truth=str(int('1' in actual))
        orders=''.join(lookup[r[k]] for k in ('AB','BA'))
        entry=dict(r,isolated=single,joint=orders,exact_set=int(actual==predset),
            exact_relations=int(actual==single),isolated_any=int(('1' in predset)==('1' in actual)),
            correct_AB=int(orders[0]==truth),correct_BA=int(orders[1]==truth),
            both_orders=int(orders[0]==orders[1]==truth),flip=int(orders[0]!=orders[1]),
            changed_context=int(r['state'][0]!=r['state'][1]))
        rows.append(entry)
        groups[(r['frame'],r['state'])].append(entry)
        for j,k in enumerate(('A','B')):
            verify(target.setdefault(r[k],actual[j])==actual[j],'inconsistent repeated item')
        rep=(bag(prompts[r['A']]['query']),bag(prompts[r['A']]['evidence']),bag(prompts[r['B']]['evidence']))
        bounds[rep][truth]+=1
        byset[rep][actual]+=1
    verify(len(target)==384 and len(groups)==48 and all(len(v)==8 for v in groups.values()),'design')
    results=[]
    for label,sub in [('all',rows)]+[(g,[r for r in rows if r['gold']==g]) for g in ('00','10','01','11')]+[
             ('same',[r for r in rows if not r['changed_context']]),('different',[r for r in rows if r['changed_context']])]:
        counter=Counter(y for r in sub for y in r['joint'])
        results.append(dict(subset=label,paired_rows=len(sub),calls=len(sub)*2,
                  contradiction=counter['1'],neutral=counter['0'],entailment=counter['E'],
                  joint_correct=sum(r['correct_AB']+r['correct_BA'] for r in sub),
                  **{k:sum(r[k] for r in sub) for k in ['both_orders','flip','exact_set','exact_relations','isolated_any']}))
    block=[]
    for (i,s),v in sorted(groups.items()):
        verify(Counter(r['gold'] for r in v)==Counter({g:2 for g in ('00','10','01','11')}),'balance')
        block.append(dict(frame=i,state=s,**{k:int(all(r[k] for r in v)) for k in ('both_orders','exact_set','exact_relations','isolated_any')}))
    summ=dict(blocks=len(block),complete_joint=sum(x['both_orders'] for x in block),
      complete_exact_sets=sum(x['exact_set'] for x in block),complete_exact_relations=sum(x['exact_relations'] for x in block),
      complete_isolated_any=sum(x['isolated_any'] for x in block),
      single_calls=len(target),true_positives=sum(y==lookup[x]=='1' for x,y in target.items()),
      false_positives=sum(y=='0' and lookup[x]=='1' for x,y in target.items()),
      correct_single=sum(y==lookup[x] for x,y in target.items()),
      max_count_any=sum(max(c.values()) for c in bounds.values()),
      max_count_exact_sets=sum(max(c.values()) for c in byset.values()))
    verify((summ['max_count_any'],summ['max_count_exact_sets'])==(336,288),'token bounds')
    for name,items in [('scores',rows),('summary',results),('blocks',block),('totals',[summ])]:
        content=csv_bytes(items)
        if sys.argv[1:]==['--write']:
            with (ROOT/(name+'.csv')).open('xb') as f:f.write(content)
        else:verify(content==(ROOT/(name+'.csv')).read_bytes(),name)
    print(csv_bytes(results).decode(),summ)
if __name__=='__main__':main()

