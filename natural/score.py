"""Score the new data offline, or regenerate lexical predictions with source text."""
from pathlib import Path
import sys,json,hashlib,csv,re,argparse
from collections import defaultdict,Counter
from build_inputs import table,csvwrite
from screen import ROOT,sha
from matcher import predict
C,I,S,F='CONTRADICTED','INSUFFICIENT','SUPPORTED','CONFLICT'
def js(p):return [json.loads(l) for l in Path(p).read_text(encoding='utf8').splitlines()]
def affirmation(x):return x.replace("MUST NOT","MUST")
def tokens(x):return set(re.findall('[a-z0-9]+',affirmation(x).lower()))
def jaccard(q,e):
    a,b=tokens(q),tokens(e)
    return len(a&b)/len(a|b)
def regenerate(folder,items):
    inputs=js(folder/'inputs.jsonl')
    assert len(inputs)==216
    out=[]
    assert set(z['id'] for z in inputs)==set(items)
    for x in inputs:
        q,e,i=x['query'],x['evidence'],x['id']
        assert items[i]['query_sha256']==sha(q) and items[i]['evidence_sha256']==sha(e)
        out.append(dict(id=i,strict=predict(q,[{'text':e}],False),recipient=predict(q,[{'text':e}],True),
                       identity=(C if 'MUST NOT' in e else S) if q==affirmation(e) else I,
                       similarity=round(jaccard(q,e),12)))
    return out
def aggregate(*v):
    if not set(v)<={C,I,S}:return 'INVALID'
    if S in v and C in v:return F
    if C in v:return C
    if S in v:return S
    return I
def check():
    for r in (ROOT/'locked.sha256').read_text().splitlines():
        d,n=r.split()
        assert sha((ROOT/n).read_bytes())==d,n
def summarize(rs):
    p=defaultdict(list)
    for r in rs:p[r['pair']].append(r['both'])
    assert all(len(v)==2 for v in p.values())
    z=dict(anchors=len(rs),pairs=len(p),oppose=sum(x['own']==C for x in rs),disregard=sum(x['cross']==I for x in rs),
           false_opposition=sum(x['cross']==C for x in rs),false_support=sum(x['cross']==S for x in rs),
           both=sum(x['both'] for x in rs),full_pairs=sum(all(v) for v in p.values()),support=sum(x['positive']==S for x in rs),
           genuine=sum(x['matching_verdict']==F for x in rs),false_conflict=sum(x['compatible_verdict']==F for x in rs),
           preserved=sum(x['positive']==S and x['compatible_verdict']==S for x in rs),triples=sum(x['triple'] for x in rs),
           abstain=sum(x[k]=='ABSTAIN' for x in rs for k in ('own','cross','positive')),
           invalid=sum(x[k]=='INVALID' for x in rs for k in ('own','cross','positive')))
    return z
def calculate(args):
    check()
    items={r['id']:r for r in table(ROOT/'key.csv')}; assert len(items)==216
    raw=ROOT/'lexical.csv'
    if args.inputs:
        fresh=regenerate(args.inputs,items)
        if not raw.exists():csvwrite(raw,fresh)
        else:assert [{k:str(v) for k,v in x.items()} for x in fresh]==table(raw)
    base=table(raw);assert set(items)=={r['id'] for r in base} and len(base)==216
    classifiers={k:{r['id']:r[k] for r in base} for k in ['strict','recipient','identity']}
    sim={r['id']:float(r['similarity']) for r in base}
    for name in ('nli','qwen'):
        p=ROOT/(name+'.jsonl')
        if not p.exists():
            if args.partial:continue
            raise FileNotFoundError(p)
        records=js(p);answers={r['id']:r['verdict'] for r in records}
        assert len(answers)==len(records)
        required={i for i,x in items.items() if name=='nli' or x['wording']=='paraphrase'}
        assert set(answers)==required
        if name=='nli':
            m=json.loads((ROOT/'nli.jsonl.manifest.json').read_text())
            assert m['output_sha256']==sha(p.read_bytes()) and m['script_sha256']==sha((ROOT/'infer_nli.py').read_bytes())
            if args.inputs:assert m['input_sha256']==sha((args.inputs/'inputs.jsonl').read_bytes())
            for r in records:
                z=r['logits'];w=max(z,key=z.get)
                assert r['nli_label']==w and r['verdict']==m['map'][w]
        else:
            m=json.loads((ROOT/'qwen_manifest.json').read_text())
            assert m['script_sha256']==sha((ROOT/'qwen_cpu.py').read_bytes())
            assert m['input_count']==len(answers)==108 and m['settings']['n_predict']==1
            heads={z[0]:k for k,z in m['labels'].items()}; assert len(heads)==3
            if args.inputs:assert m['input_sha256']==sha((args.inputs/'paraphrase.jsonl').read_bytes())
            for r in records:
                ids=r['token_ids']
                label=heads.get(ids[0],'INVALID') if len(ids)==1 else 'INVALID'
                assert label==r['prediction'] and r['verdict']=={'SUPPORT':S,'OPPOSE':C,'IRRELEVANT':I}.get(label,'INVALID')
        classifiers[name]=answers
    results=[];summary=[];bydoc=[];omissions=[];rank=[]
    for wording in ['literal','paraphrase']:
        part=[r for r in items.values() if r['wording']==wording]
        cases=defaultdict(dict)
        for r in part:cases[r['anchor']][r['kind']]=r['id']
        assert len(cases)==36
        for k,o in sorted(cases.items()):
            x,y=sim[o['own']],sim[o['cross']]
            rank.append(dict(wording=wording,anchor=k,own=x,cross=y,tie=int(x==y),correct=int(x>y)))
        for name,preds in classifiers.items():
            if name=='qwen' and wording!='paraphrase':continue
            rows=[]
            for anchor,p in sorted(cases.items()):
                data=items[p['own']]
                a,b,d=[preds[p[k]] for k in ['own','cross','positive']]
                x,y=aggregate(d,a),aggregate(d,b)
                row=dict(wording=wording,method=name,rfc=data['rfc'],pair=data['pair'],anchor=anchor,
                         own=a,cross=b,positive=d,both=int(a==C and b==I),matching_verdict=x,
                         compatible_verdict=y,triple=int((d,x,y)==(S,F,S)))
                assert row['triple']==int(d==S and a==C and b in [I,S])
                rows.append(row)
            results+=rows
            entry=dict(wording=wording,method=name,**summarize(rows))
            summary.append(entry);print(wording,name,' '.join(f'{k}={v}' for k,v in entry.items() if k not in ['wording','method']))
            for n in sorted(set(r['rfc'] for r in rows)):
                bydoc.append(dict(wording=wording,method=name,rfc=n,**summarize([x for x in rows if x['rfc']==n])))
                omissions.append(dict(wording=wording,method=name,omitted_rfc=n,**summarize([x for x in rows if x['rfc']!=n])))
    for w in ['literal','paraphrase']:
        sub=[r for r in rank if r['wording']==w]
        print('Jaccard',w,sum(x['correct'] for x in sub),'ties',sum(x['tie'] for x in sub))
    args.out.mkdir(exist_ok=True,parents=True)
    for name,z in [('scores',summary),('by_document',bydoc),('omit_document',omissions),('decisions',results),('retrieval',rank)]:
        csvwrite(args.out/(name+'.csv'),z)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run without -O')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--inputs',type=Path,help='Optional directory from build_inputs.py')
    p.add_argument('--out',type=Path,default=ROOT/'results')
    p.add_argument('--partial',action='store_true',help='Allow exploratory use with missing neural runs')
    calculate(p.parse_args())

