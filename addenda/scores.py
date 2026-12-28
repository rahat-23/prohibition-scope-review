"""Descriptive threshold and source-pair analyses for the same 36 paraphrased duties."""
import math,csv,json,io,sys
from pathlib import Path
from collections import defaultdict
HERE=Path(__file__).resolve().parent
DATA=HERE.parent/'natural'
def read(f):
    with (DATA/f).open(encoding='utf-8-sig',newline='') as stream:return list(csv.DictReader(stream))
def save(name,rows):
    f=io.StringIO(newline='')
    w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    data=f.getvalue().encode()
    if sys.argv[1:]==['--write']:
        with (HERE/name).open('xb') as out:out.write(data)
    elif data!=(HERE/name).read_bytes():raise ValueError(name)
def prob(d):
    z={k:math.exp(v-max(d.values())) for k,v in d.items()}
    return z['contradiction']/sum(z.values())
def grid(rows,observed=True):
    v=sorted(set(x for r in rows for x in (r['a'],r['b'])))
    return [0.]+(v if observed else [(x+y)/2 for x,y in zip(v,v[1:])])+[1.000001]
def choose(rows,observed):
    return max(grid(rows,observed),key=lambda t:(sum((r['a']>=t)+(r['b']<t) for r in rows),-t))
def grouped(rows,scope):
    gs=defaultdict(list)
    for r in rows:gs[r.get(scope,'all')].append(r)
    return gs
def successes(g,t):
    return sum(r['b']<t<=r['a'] for r in g)
def main():
    key=defaultdict(dict)
    for r in read('key.csv'):
        if r['wording']=='paraphrase' and r['kind'] in ('own','cross'):
            key[r['rfc'],r['pair'],r['anchor']][r['kind']]=r['id']
    assert len(key)==36 and all(set(v)=={'own','cross'} for v in key.values())
    logits={x['id']:x['logits'] for x in map(json.loads,(DATA/'nli.jsonl').read_text().splitlines())}
    archive={(r['metric'],r['anchor']):r for r in read('results/ranking_check.csv')}
    stats,bygroup=[],[]
    for label,score in [('NLI contradiction probability',{i:prob(v) for i,v in logits.items()}),
                        ('Jaccard',{r['id']:float(r['similarity']) for r in read('lexical.csv')})]:
        rows=[dict(rfc=d,pair=p,anchor=a,a=score[v['own']],b=score[v['cross']]) for (d,p,a),v in sorted(key.items())]
        for r in rows:
            train=[v for v in rows if v['rfc']!=r['rfc']]
            t=choose(train,False)
            r.update(rank=int(r['a']>r['b']),held=successes([r],t),observed=successes([r],choose(train,True)))
            v=archive[label,r['anchor']]
            assert abs(t-float(v['threshold']))<1.e-10 and r['held']==int(v['both']) and r['rank']==int(v['rank'])
        out=dict(metric=label,rank=sum(v['rank'] for v in rows),held=sum(v['held'] for v in rows),
                 observed=sum(v['observed'] for v in rows))
        pairs=grouped(rows,'pair')
        assert len(pairs)==18 and all(len(g)==2 for g in pairs.values())
        for k in ['rank','held']:
            out[k+'_whole_pairs']=sum(all(r[k] for r in g) for g in pairs.values())
        for group in ('global','rfc','pair','anchor'):
            count=0
            for tag,g in grouped(rows,group).items():
                t=max(grid(g),key=lambda t:(successes(g,t),-t))
                n=successes(g,t)
                assert n==max(successes(g,y) for y in grid(g,False))
                count+=n
                bygroup.append(dict(metric=label,scope=group,unit=tag,n=len(g),maximum=n,
                                    rank=sum(r['rank'] for r in g),held=sum(r['held'] for r in g),example_cutoff=t))
            out[group+'_maximum']=count
        assert out['rank']==out['anchor_maximum']
        stats.append(out)
        print(out)
    save('thresholds.csv',stats)
    save('groups.csv',bygroup)
if __name__=='__main__':main()

