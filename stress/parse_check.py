"""Cross-check results from rendered prompts and raw logits without the generated key.
The query-order sensitivity comparison is retrospective.
"""
from pathlib import Path
import json,re
from collections import defaultdict,Counter
P=Path(__file__).parent
def items(name):
    for s in (P/name).read_text(encoding='utf8').splitlines():yield json.loads(s)
preds={r['id']:max(r['logits'],key=r['logits'].get) for r in items('nli.jsonl')}
def decode(s):
    cond,transfer=s.removeprefix('When ').removesuffix('.').split(', the ')
    states=[tuple(x.removeprefix('the ').split(' is ')) for x in cond.split(' and ')]
    return states,transfer
def opp(label):
    return int(label=='contradiction')
def compute():
    qgroups=defaultdict(dict)
    pgroups=defaultdict(dict)
    correct=Counter()
    single=Counter()
    for x in items('inputs.jsonl'):
        q,duty=decode(x['query'])
        state=dict(q)
        assert len(state)==2 and ' must not ' not in duty
        bits=[]
        for sentence in x['evidence'].split('. '):
            cond,ban=decode(sentence)
            assert len(cond)==1 and ' must not ' in ban and ban.replace(' must not ',' must ')==duty
            tag,val=cond[0]
            bits.append((tag,int(state[tag]==val)))
        response=preds[x['id']]
        if len(bits)==1:
            single[bits[0][1],response]+=1
            continue
        assert len(bits)==2 and set(dict(bits))==set(state)
        n=sum(dict(bits).values())
        gold='contradiction' if n else 'neutral'
        correct[n]+=int(response==gold)
        diff=int(len(set(state.values()))>1)
        qgroups[diff,tuple(sorted(q)),duty,x['evidence']][tuple(q)]=response
        pgroups[diff,x['query'],tuple(sorted(x['evidence'].rstrip('.').split('. ')))][x['evidence']]=response
    assert correct==Counter({0:1,1:330,2:192})
    assert sum(single.values())==384 and single[1,'contradiction']==122 and single[0,'contradiction']==134
    for name,groups in [('Query conjuncts',qgroups),('Prohibitions',pgroups)]:
        assert len(groups)==384 and all(len(v)==2 for v in groups.values())
        flips=[k for k,v in groups.items() if len(set(v.values()))>1]
        print(name,len(flips),'of 384',sum(k[0] for k in flips),'in 192 with different state words')
        if groups is qgroups:assert (len(flips),sum(k[0] for k in flips))==(53,52)
        else:assert len(flips)==3
if __name__=='__main__':compute()

