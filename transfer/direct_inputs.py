"""Build three unlabelled evidence sets per duty using the reconstructed clause.jsonl."""
from pathlib import Path
import sys, csv, json, hashlib
HERE=Path(__file__).resolve().parent
def h(x):return hashlib.sha256(x.encode()).hexdigest()
def build(src):
    data={x['id']:x for x in map(json.loads,Path(src).read_text(encoding='utf8').splitlines())}
    with (HERE/'key.csv').open(encoding='utf8') as f: rows=list(csv.DictReader(f))
    assert len(rows)==len(data)==72 and set(data)=={r['id'] for r in rows}
    groups={}
    for r in rows:
        t=data[r['id']]
        assert h(t['evidence'])==r['evidence_sha256'] and h(t['query'])==r['query_sha256']
        groups.setdefault((r['pair'],r['side']),{})[int(r['view'])]=t
    assert len(groups)==24
    cases=[];keys=[]
    for (pair,side),g in sorted(groups.items()):
        assert set(g)=={0,1,2} and len({v['query'] for v in g.values()})==1
        q=g[0]['query'];d=g[0]['evidence']
        for j in range(3):
            ev=d if j==0 else d+'\n'+g[j]['evidence']
            assert len(ev.splitlines())==1+(j>0)
            i=h(q+'\n'+ev+' direct')[:18]
            cases.append(dict(id=i,evidence=ev,query=q))
            keys.append(dict(id=i,pair=pair,side=side,view=j,query_sha256=h(q),evidence_sha256=h(ev)))
    assert len({x['id'] for x in cases})==72
    return sorted(cases,key=lambda r:r['id']),keys
def write(folder):
    cases,keys=build(folder/'clause.jsonl')
    (folder/'direct.jsonl').write_bytes(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in cases).encode())
    with (folder/'direct_key.csv').open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(keys[0]),lineterminator='\n')
        w.writeheader();w.writerows(keys)
    released=HERE/'direct_key.csv'
    if released.exists():assert released.read_bytes()==(folder/'direct_key.csv').read_bytes()
    print('Verified and constructed 72 direct reviews for 24 duties.')
if __name__=='__main__':write(Path(sys.argv[1]))
