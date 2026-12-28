"""Post-hoc counterbalancing diagnostic. Run with Python 3."""
from itertools import product
from collections import Counter
from pathlib import Path
import json, random
from matcher import predict
root = Path(__file__).resolve().parent
states = {(False,False):'INSUFFICIENT',(True,False):'SUPPORTED',
          (False,True):'CONTRADICTED',(True,True):'CONFLICT'}
base=('dispatcher','operator','send','report','maintenance')
def render(frame,negative=False):
    actor, recipient, action, obj, condition = frame
    modal='must not' if negative else 'must'
    return f'The {actor} {modal} {action} the {obj} to the {recipient} during {condition}.'
def block(frame,bits):
    return [render(frame if relevant else (*frame[:3],'receipt',frame[4]), sign)
            for sign,relevant in enumerate(bits)]
pairs=[]
def add(group,case_id,inputs,labels):
    cases=[]
    for (q,e),answer in zip(inputs,labels):
        items=[{'text':s} for s in e]
        cases.append(dict(query=q,evidence=e,expected=answer,strict=predict(q,items,False),recipient=predict(q,items,True)))
    pairs.append(dict(group=group,id=case_id,cases=cases))
frames={'role':('operator','dispatcher',*base[2:]),
        'condition':(*base[:4],'recovery'),
        'action':(*base[:2],'forward',*base[3:])}
for k,(a,b) in enumerate(product(states,repeat=2)):
    for group in (*frames,'evidence replacement'):
        if group=='evidence replacement':
            inputs=[(render(base),block(base,bits)) for bits in (a,b)]
        else:
            other=frames[group]
            evidence=block(base,a)+block(other,b)
            random.Random(k+117).shuffle(evidence)
            inputs=[(render(frame),evidence) for frame in (base,other)]
        add(group,str(k),inputs,[states[a],states[b]])
for i,r in enumerate(json.loads((root/'passages.json').read_text())):
    inputs=[]; labels=[]
    for actor,receiver in [('server','client'),('client','server')]:
        inputs.append((r['template'].format(a=actor,b=receiver),[r['passage']]))
        labels.append('SUPPORTED' if actor==r['actor'] else 'INSUFFICIENT')
    add('RFC',str(i),inputs,labels)
for g in (*frames,'evidence replacement','RFC'):
    rows=[r['cases'] for r in pairs if r['group']==g]
    if g!='RFC':
        assert len({tuple(c['expected'] for c in pair) for pair in rows})==16
    for m in ['strict','recipient']:
        correct=sum(c[m]==c['expected'] for pair in rows for c in pair)
        both=sum(all(c[m]==c['expected'] for c in pair) for pair in rows)
        print(g,m,correct,'/',2*len(rows),'views;',both,'/',len(rows),'pairs')
(root/'predictions.json').write_text(json.dumps(pairs,indent=2))
