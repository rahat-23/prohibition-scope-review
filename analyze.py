"""Offline reanalysis. Python 3.10+, standard library. Run without -O."""
import csv, hashlib, json, re
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile
from matcher import predict, NEGATIVE, vocabulary
import verify_clause_scope as cl
if not __debug__:
    raise RuntimeError("Disable optimized execution to retain assertions")
root=Path(__file__).resolve().parent
folder=root/'analysis'
folder.mkdir(exist_ok=True)
def write(name,rows):
    with (folder/(name+'.csv')).open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def bag(text):
    return tuple(sorted(re.findall(r'[a-z0-9]+',text.lower())))
def signature(case,mode):
    q,es=case['query'],case['evidence']
    if mode=='tests':
        return tuple(sorted((int(bool(NEGATIVE.search(e['text']))),bool(vocabulary(q)) and vocabulary(q)<=vocabulary(e['text'])) for e in es))
    items=[(e['id'] if mode=='ids' else '',bag(e['text'])) for e in es]
    return bag(q),tuple(items if mode=='order' else sorted(items))
def verdict(labels):
    if 'INVALID' in labels: return 'INVALID'
    return { (0,0):'INSUFFICIENT',(1,0):'SUPPORTED',(0,1):'CONTRADICTED',(1,1):'CONFLICT'}['SUPPORT' in labels,'OPPOSE' in labels]
def name(mid):
    if mid.startswith(('baseline','reference')): return mid.split('/')[1]
    return ('Qwen' if mid.startswith('Qwen') else 'Phi')+(' items' if mid.endswith('itemwise') else ' direct')
cl.main()
G,X,prompts,groups=cl.read_data()
keys=set(G)
Y={i:g['expected_status'] for i,g in G.items()}
B={i:g['base_id'] for i,g in G.items()}
bases=defaultdict(list)
for i,b in B.items(): bases[b].append(i)
assert len(bases)==48 and all(len(v)==4 and len({X[i]['query'] for i in v})==1 for v in bases.values())
protocol=root/'probes/protocol'
refs=json.loads((protocol/'reference.json').read_text(encoding='utf-8'))
old=json.loads((protocol/'baseline_predictions.json').read_text(encoding='utf-8'))
with (protocol/'screening.csv').open(newline='',encoding='utf-8') as h:
    screen=list(csv.DictReader(h))
assert len(refs)==12 and len(old)==48
assert {(r['case_id'],r['model']) for r in old}=={(r['pair']+'-'+side,rule) for r in refs for side in ('original','reversed') for rule in ('strict','recipient')}
from frozen import read_rows, model_calls, exact_decision
preds=read_rows('predictions')
calls=model_calls()
P=defaultdict(dict)
for r in preds:
    if r['case_id'] in G: P['initial',name(r['method_id'])][r['case_id']]=r['predicted_status']
for i,x in X.items():
    assert P['initial','strict_token'][i]==predict(x['query'],x['evidence'],False)
    P['posthoc','recipient'][i]=predict(x['query'],x['evidence'],True)
    P['posthoc','polarity_only'][i]=verdict(['OPPOSE' if NEGATIVE.search(e['text']) else 'SUPPORT' for e in x['evidence']])
fresh=json.loads((root/'fresh/input.json').read_text())
RX={}; RY={}; RB={}; D={}
for r in refs:
    for side in ('original','reversed'):
        i=r['pair']+'-'+side
        RX[i]=dict(query=r[side],evidence=[dict(id='E1',text=r['original'])])
        RY[i]=r['expected_'+side]; RB[i]=r['pair']; D[i]=r['direction_basis']
for j,r in enumerate(fresh,1):
    for side,key in [('original','supported'),('reversed','reversed')]:
        b='para%02d'%j;i=b+'-'+side
        RX[i]=dict(query=r[key],evidence=[dict(id='E1',text=r['evidence'])])
        RY[i]='SUPPORTED' if side=='original' else 'INSUFFICIENT'
        RB[i]=b;D[i]='paraphrased'
RP=defaultdict(dict)
for i,c in RX.items():
    for flag,m in [(False,'strict'),(True,'recipient')]:
        RP[m][i]=predict(c['query'],c['evidence'],flag)
for r in old:
    if r['model'] in RP: assert RP[r['model']][r['case_id']]==r['prediction']
def check_direct(r,x):
    msg=[dict(role='system',content=prompts['system']),dict(role='user',content=prompts['direct']+'\nINPUT:\n'+cl.canonical(dict(query=x['query'],evidence=x['evidence'])))]
    assert hashlib.sha256(cl.canonical(msg).encode()).hexdigest()==r['messages_sha']
    raw=exact_decision(r)
    pred=raw if raw in set(Y.values()) else 'INVALID'
    assert pred==r['prediction'] and r['valid']==(pred!='INVALID')
    return pred
direct=defaultdict(dict)
for r in calls:
    if r['arm']=='direct_status':
        i=r['case_id'];direct['initial',name(r['method_id'])][i]=check_direct(r,X[i])
with ZipFile(root/'paired/Paired_Decoding_FP32_Results.zip') as z:
    for f in sorted(z.namelist()):
        if not f.endswith('.json') or not ('/calls/' in f or '/cases/' in f):continue
        data,arm=f.split('/')[:2]
        run='free' if arm=='original' else 'fixed'
        r=json.loads(z.read(f));i=r['case_id'];m=name(r['method_id'])
        if '/calls/' in f:
            if r['arm']=='direct_status':
                direct[run,m][i]=check_direct(r,(X if data=='controlled' else RX)[i])
        elif data=='controlled': P[run,m][i]=r['predicted_status']
        else: RP[run+' '+m][i]=r['predicted_status']
for (run,m),pr in direct.items():
    assert set(pr)==keys.union(set() if run=='initial' else {i for i in RX if i.startswith('RFC')})
    for i,y in pr.items(): assert y==(P[run,m][i] if i in G else RP[run+' '+m][i])
assert len(direct)==6
bound=[];partition=[];ids={};pairs=[]
for mode in ('bags','order','ids','tests'):
    cells=defaultdict(list)
    for i in sorted(G): cells[signature(X[i],mode)].append(i)
    imp=set();ub=0;mix=0
    for n,(k,v) in enumerate(cells.items(),1):
        counts=Counter(Y[i] for i in v);ub+=max(counts.values())
        mix+=len(counts)>1
        for b in set(B[i] for i in v):
            if len({Y[i] for i in v if B[i]==b})>1:imp.add(b)
        for i in v:
            partition.append(dict(mode=mode,cell=n,case=i,base=B[i],variant=G[i]['variant'],gold=Y[i],cell_size=len(v),labels=len(counts)))
        if mode=='bags' and len(v)>1:
            assert len(v)==len(counts)==2 and len({B[i] for i in v})==1
            assert [e['id'] for e in X[v[0]]['evidence']]!=[e['id'] for e in X[v[1]]['evidence']]
            pairs.append(v)
            for i in v: ids[i]=n
    bound.append(dict(mode=mode,signatures=len(cells),mixed=mix,max_correct=ub,scenario_upper=48-len(imp)))
assert len(pairs)==36 and len(ids)==72
assert [r['max_correct'] for r in bound]==[156,164,192,154]
write('bounds',bound);write('partition',partition);print(bound)
def sign_order(i):
    signs={a['id']:a['polarity'] for a in G[i]['formal_evidence']}
    return [signs[e['id']] for e in X[i]['evidence']]
summary=[];detailed=[];contrasts=[];worlds=[];nonempty=[];perclass=[]
for (run,m),pr in sorted(P.items()):
    assert set(pr)==keys
    ok={i:int(y==Y[i]) for i,y in pr.items()}
    full=sum(all(ok[i] for i in v) for v in bases.values())
    pair=sum(all(ok[i] for i in v) for v in pairs)
    a=sum(ok[i] for i in ids)
    for i in sorted(G):
        detailed.append(dict(run=run,method=m,case=i,world=G[i]['world_id'],base=B[i],family=G[i]['family'],variant=G[i]['variant'],pair_id=ids.get(i,''),gold=Y[i],pred=pr[i],correct=ok[i]))
    for w in sorted({g['world_id'] for g in G.values()}):
        iw=[i for i in G if G[i]['world_id']==w]
        worlds.append(dict(run=run,method=m,world=w,total=sum(ok[i] for i in iw),collision=sum(ok[i] for i in iw if i in ids),other=sum(ok[i] for i in iw if i not in ids)))
    fg=[];num=Counter()
    for y in sorted(set(Y.values())):
        t=sum(ok[i] for i in G if Y[i]==y)
        n=sum(a==y for a in Y.values());q=sum(a==y for a in pr.values())
        fg.append(2*t/(n+q));perclass.append(dict(run=run,method=m,gold=y,n=n,correct=t,predicted=q))
    non=Counter(pr[i] for i in G if Y[i]=='INSUFFICIENT' and X[i]['evidence'])
    nonempty.append(dict(run=run,method=m,**{s:non[s] for s in ['SUPPORTED','CONTRADICTED','CONFLICT','INSUFFICIENT','INVALID']}))
    summary.append(dict(run=run,method=m,correct=sum(ok.values()),invalid=sum(y=='INVALID' for y in pr.values()),macro_F1=round(25*sum(fg),2),complete=full,paired_views=a,singletons=sum(ok.values())-a,both=pair,nonempty=non['INSUFFICIENT'],empty=sum(ok[i] for i in G if not X[i]['evidence']),agreement_polarity=sum(v==P['posthoc','polarity_only'][i] for i,v in pr.items())))
    for b,v in sorted(bases.items()):
        d={G[i]['variant']:i for i in v};fam=G[v[0]]['family']
        start,end={'role_binding':('matching_obligation','sender_recipient_swap'),'scope_binding':('matching_prohibition','swapped_roles_prohibition'),'action_binding':('add_matching_prohibition','add_wrong_action_prohibition'),'evidence_change':('add_matching_prohibition','add_irrelevant_prohibition')}[fam]
        x,y=d[start],d[end];contrasts.append(dict(run=run,method=m,base=b,family=fam,first=x,second=y,gold_A=Y[x],gold_B=Y[y],prediction_A=pr[x],prediction_B=pr[y],both=ok[x]*ok[y],same=pr[x]==pr[y],same_sign_order=sign_order(x)==sign_order(y)))
write('cases',detailed);write('contrasts',contrasts);write('methods',summary);write('worlds',worlds);write('nonempty',nonempty);write('perclass',perclass)
print((folder/'methods.csv').read_text())
replays=[]
replay_views=[]
for (stage,mid),records in groups.items():
    run={'FP32 unrestricted':'free','FP32 constrained':'fixed','frozen':'initial'}[stage];m=name(mid);items=defaultdict(dict)
    for r in records:items[r['case_id']][r['evidence_id']]=r['prediction']
    for mask in ["none","reference","all_negative"]:
        if mask!="none" and run!="fixed":continue
        correct={};exact=0;changed=0;removed=0
        for i,g in G.items():
            labs=dict(items[i])
            assert set(labs)=={x['id'] for x in g['formal_evidence']}
            if mask!="none":
                for e in g['formal_evidence']:
                    if e['polarity']==-1 and (mask=='all_negative' or e['fields']!=g['formal_query']):
                        assert labs[e['id']]=='OPPOSE';labs[e['id']]='IRRELEVANT';removed+=1
            p=verdict(set(labs.values()))
            if mask!="none": changed+=p!=P[run,m][i]
            else: assert p==P[run,m][i]
            correct[i]=p==Y[i]
            if run=='fixed':
                replay_views.append(dict(method=m,mask=mask,case=i,variant=g['variant'],
                                         reference=Y[i],observed=P[run,m][i],recomputed=p,
                                         recovered=int(correct[i] and P[run,m][i]!=Y[i]),
                                         lost=int(not correct[i] and P[run,m][i]==Y[i])))
            exact+=p!='INVALID' and all(sorted(k for k,v in labs.items() if v==label)==sorted(g[field]) for label,field in [('SUPPORT','supporting_ids'),('OPPOSE','opposing_ids')])
        replays.append(dict(run=run,method=m,mask=mask,items_dropped=removed,changed=changed,correct=sum(correct.values()),exact_sets=exact,complete=sum(all(correct[i] for i in v) for v in bases.values())))
write('replay_views',replay_views)
write('replay',replays);print((folder/'replay.csv').read_text())
rfc=[]
for b in sorted(set(RB.values())):
    a=b+'-original';c=b+'-reversed'
    for m,pr in sorted(RP.items()):
        if a not in pr:continue
        rfc.append(dict(pair=b,basis=D[a],same_bag=bag(RX[a]['query'])==bag(RX[c]['query']),method=m,original=pr[a],reversed=pr[c],both=int(pr[a]==RY[a] and pr[c]==RY[c])))
write('rfc_pairs',rfc)
for track,n in [('para',12),('RFC',5)]:
    assert sum(r['same_bag'] and r['pair'].startswith(track) and r['method']=='strict' for r in rfc)==n
for model in ['Phi','Qwen']:
    for run in ['fixed','free']:
        sub=[r for r in rfc if r['method']==run+' '+model+' direct']
        assert len(sub)==12 and all(r['original']=='SUPPORTED' and r['reversed']!='INSUFFICIENT' for r in sub)
        print(run,model,Counter(r['reversed'] for r in sub),Counter(r['reversed'] for r in sub if r['same_bag']))

# Sensitivity to leaving out any one vocabulary configuration.
sensitivity=[]
for w in sorted({g['world_id'] for g in G.values()}):
    delta=lambda i: int(P['initial','strict_token'][i]==Y[i])-int(P['fixed','Qwen items'][i]==Y[i])
    subset=[i for i in G if G[i]['world_id']!=w]
    sensitivity.append(dict(omitted_world=w,strict_lead_all=sum(map(delta,subset)),
                           qwen_lead_matched=-sum(delta(i) for i in subset if i in ids)))
write('leave_one_out',sensitivity)
assert Counter(r['strict_lead_all'] for r in sensitivity)=={16:6,17:6}
assert Counter(r['qwen_lead_matched'] for r in sensitivity)=={5:6,6:6}
assert Counter(x['outcome'] for x in screen)=={'selected':12,'excluded':43,'cap':6}
selected={f"RFC{x['rfc']}-{int(x['index']):02}":x for x in screen if x['outcome']=='selected'}
assert set(selected)=={r['pair'] for r in refs}
for r in refs:
    x=selected[r['pair']]
    assert (int(x['rfc']),x['section'],int(x['paragraph_start']))==(r['rfc'],r['section'],r['paragraph_start'])
    assert x['sentence_sha256']==hashlib.sha256(r['original'].encode('utf-8')).hexdigest()
# The separate sensitivity analysis uses only grouped data in verify_review.py.
dhcp=(root/'probes/dhcp_example.txt').read_text(encoding='utf-8').strip()
# A purposively chosen worked example. Excluded from all study scores.
start=dhcp.index('When the server receives a Confirm message, the server determines')
end='the server MUST NOT send a Reply to the client.'
evidence=dhcp[start:dhcp.index(end,start)+len(end)]
example=[]
for a,b in [('server','client'),('client','server')]:
    query=f'If the server is unable to perform this test, must the {a} send a Reply to the {b}?'
    example.append(dict(source='RFC 8415, section 18.3.3',query=query,evidence=evidence,
        strict=predict(query,[{'text':evidence}],False),recipient=predict(query,[{'text':evidence}],True)))
assert bag(example[0]['query'])==bag(example[1]['query'])
assert [r['strict'] for r in example]==['CONTRADICTED','CONTRADICTED']
assert [r['recipient'] for r in example]==['CONTRADICTED','INSUFFICIENT']
(folder/'worked_example.json').write_text(json.dumps(example,indent=2)+'\n',encoding='utf-8')
pairs_file=json.loads((root/'counterbalance/predictions.json').read_text())
balance=[]
for family in ['role','condition','action','evidence replacement','RFC']:
    subset=[p['cases'] for p in pairs_file if p['group']==family]
    for flag,method in [(False,'strict'),(True,'recipient')]:
        for pair in subset:
            for case in pair:
                assert case[method]==predict(case['query'],[dict(text=t) for t in case['evidence']],flag)
        balance.append(dict(family=family,method=method,pairs=len(subset),
                            complete=sum(all(c[method]==c['expected'] for c in p) for p in subset)))
write('balance',balance)
for key,pr in P.items():
    if key[0] in ['fixed','free']:
        single=[r for r in contrasts if (r['run'],r['method'])==key and r['family']=='scope_binding']
        assert len(single)==12 and all(r['prediction_A']==r['prediction_B']=='CONTRADICTED' for r in single)
print('All offline reanalysis checks passed.')
