"""Fetch/verify source editions and reconstruct blind inputs and reference labels."""
from pathlib import Path
import re,sys,csv,json,collections
from screen import sources,sha,ROOT
def csvwrite(p,rows):
    with p.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n");w.writeheader();w.writerows(rows)
def lines(path,rows):
    path.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding="utf8")
def table(p):
    with p.open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))
def build(folder):
    folder=Path(folder)
    docs,hits=sources(folder)
    pool={h["key"]:h for h in hits}
    pairs=[x.split('|') for x in (ROOT/'contrasts.psv').read_text(encoding="utf8").splitlines() if x.strip()]
    assert len(pairs)==18 and len({k for x in pairs for k in x[:2]})==36
    items=[];key=[];anchors=[]
    for i,(left,right,span,why,p1,p2) in enumerate(pairs,1):
        for tag,own,other,paraphrase in [('A',left,right,p1),('B',right,left,p2)]:
            a,b=pool[own],pool[other];n=a['rfc'];t=a['text']
            assert a['screen']==b['screen']=='inspect' and n==b['rfc'] and t.count('MUST NOT')==1
            raw=(folder/f'{n}.txt').read_bytes().decode('utf8')
            m=list(re.finditer(r'\s+'.join(map(re.escape,t.split())),raw))
            assert len(m)==1,(own,len(m))
            m=m[0];prefix=raw[:m.start()]
            sec=re.findall(r'^((?:[0-9]+|[A-Z])(?:\.\d+)*)\. +[^\n]+',prefix,re.M)[-1]
            assert sec, own  # The original line positions take precedence over block boundaries.
            anchors.append(dict(pair=f'P{i:02}',side=tag,key=own,rfc=n,section=sec,
                                line=prefix.count('\n')+1,start=m.start(),end=m.end(),sha256=sha(t)))
            pos=t.replace('MUST NOT','MUST')
            for wording,q in [('literal',pos),('paraphrase',paraphrase)]:
                assert pos!=paraphrase
                for kind,ev,label in [('own',t,'CONTRADICTED'),('cross',b['text'],'INSUFFICIENT'),('positive',pos,'SUPPORTED')]:
                    token=sha('review-v1|'+ev+'|'+q)[:18]
                    items.append(dict(id=token,query=q,evidence=ev))
                    key.append(dict(id=token,pair=f'P{i:02}',anchor=own,partner=other,rfc=n,wording=wording,kind=kind,
                                    expected=label,query_sha256=sha(q),evidence_sha256=sha(ev)))
    assert len({k['id'] for k in key})==len(items)==216
    key.sort(key=lambda r:r['id']);items.sort(key=lambda r:r['id'])
    csvwrite(folder/'anchors.csv',anchors);csvwrite(folder/'key.csv',key)
    lines(folder/'inputs.jsonl',items)
    ids={k['id'] for k in key if k['wording']=='paraphrase'}
    lines(folder/'paraphrase.jsonl',[x for x in items if x['id'] in ids])
    for doc in docs:
        n=doc['rfc']
        doc['accepted']=sum(x['rfc']==n for x in anchors)
    csvwrite(folder/'documents.csv',docs)
    screen=[]
    for h in hits:
        k=h['key'];reason=h['screen']
        if reason=='inspect':
            reason='not selected in purposive pairing'
            if k in {x['key'] for x in anchors}:reason='retained'
            elif k in ['7644-03','7644-05','7644-06']:reason='SCIM pair omitted after context check, see analysis plan'
            elif h['rfc']==5389:reason='no self-contained match selected, contextual or composite restrictions'
            elif h['rfc']==8621:reason='no suitable cross-pair selected within document'
            elif k in ('9111-19','9111-20','9111-21','9111-24','9111-35','4918-17','4918-18','4918-22','4918-25','4918-29','4918-34','4918-43','4918-45','4918-48','9112-21','9112-22'):reason='scope depends on surrounding text'
        screen.append({**{k:v for k,v in h.items() if k not in ('text','section')},'decision':reason})
    csvwrite(folder/'screening.csv',screen)
    for name in ['documents.csv','screening.csv','key.csv','anchors.csv']:
        if (ROOT/name).exists():
            assert (ROOT/name).read_bytes()==(folder/name).read_bytes(),f'{name} differs from frozen edition'
    print('mentions, candidates, inspected, retained',*[sum(r[k] for r in docs) for k in ['mentions','candidates','inspect','accepted']])
    print('Input files',*[f'{n} {sha((folder/n).read_bytes())}' for n in ['inputs.jsonl','paraphrase.jsonl']])
if __name__=='__main__':build(sys.argv[1] if len(sys.argv)>1 else 'work')

