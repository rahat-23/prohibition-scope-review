"""Check manuscript quantities after analyze.py. Python 3.10+, standard library."""
from pathlib import Path
from collections import Counter
import csv
import json
from io import StringIO
if not __debug__:
    raise RuntimeError('Run without -O')
root=Path(__file__).resolve().parent
def rows(file):
    with (root/(file+'.csv')).open(encoding='utf-8',newline='') as f:
        return list(csv.DictReader(f))
m={(r['run'],r['method']):r for r in rows('analysis/methods')}
cases=rows('analysis/cases')
assert len(cases)==17*192
for r in m.values():
    assert int(r['correct'])==int(r['paired_views'])+int(r['singletons'])
from frozen import read_rows as original, study
def check_initial():
    for r in original('summary'):
        mid=r['method_id']
        if mid.startswith(('Qwen','microsoft')):
            mid=('Phi' if 'Phi' in mid else 'Qwen')+(' items' if mid.endswith('itemwise') else ' direct')
        else: mid=mid.split('/')[1]
        a=m['initial',mid]
        assert (int(a['correct']),int(a['invalid']),int(a['complete']),float(a['macro_F1']))==(int(r['n_correct']),int(r['n_invalid']),int(r['n_base_groups_all_correct']),round(100*float(r['macro_f1_four_classes']),2))
    labels=study()[1].values()
    assert Counter(r['expected_status'] for r in labels if r['split']=='test')==dict(SUPPORTED=84,INSUFFICIENT=60,CONFLICT=24,CONTRADICTED=24)
    pair=next(r for r in original('paired_method') if r['method_a']=='baseline/strict_token' and 'Phi' in r['method_b'] and r['method_b'].endswith('direct_status'))
    assert [round(-100*float(pair[k]),2) for k in ['delta_accuracy_b_minus_a','delta_ci_high','delta_ci_low']]==[20.83,17.71,23.44]
check_initial()
for method,expected in [('Qwen direct',(106,25,81,1,1)),('Qwen items',(136,42,94,6,6)),('Phi direct',(114,37,77,1,1)),('Phi items',(125,36,89,0,0))]:
    assert tuple(int(m['fixed',method][k]) for k in ['correct','paired_views','singletons','both','complete'])==expected
contrast=rows('analysis/contrasts')
for name,counts in [('strict_token',[0,0,0,12]),('recipient',[12]*4),('polarity_only',[0]*4),('Qwen direct',[1,0,0,0]),('Qwen items',[6,0,0,0]),('Phi direct',[0,0,1,1]),('Phi items',[0]*4)]:
    run='initial' if name=='strict_token' else ('posthoc' if name in ['recipient','polarity_only'] else 'fixed')
    sel=[r for r in contrast if r['run']==run and r['method']==name]
    assert len(sel)==48 and sum(r['same_sign_order']=='False' for r in sel)==15
    assert [sum(int(r['both']) for r in sel if r['family']==f) for f in ('role_binding','scope_binding','evidence_change','action_binding')]==counts
d=rows('clause_audit/clause_summary')
for model,n in [('Qwen',16),('Phi',5)]:
    for arm in ('FP32 constrained','FP32 unrestricted'):
        xs=[r for r in d if r['run']==arm and model in r['model'] and r['unit']=='distinct prompts']
        assert sum(int(r['oppose']) for r in xs if r['expected']=='IRRELEVANT' and r['polarity']=='prohibited')==36
        if arm=='FP32 constrained':
            assert sum(int(r['correct']) for r in xs if r['scope']=='applicable')==108
            assert sum(int(r['correct']) for r in xs if r['scope']!='applicable')==n
for name,expected in [('Qwen items',[(136,6),(172,28),(124,0)]),('Phi items',[(125,0),(161,17),(113,0)])]:
    rep=[r for r in rows('analysis/replay') if r['run']=='fixed' and r['method']==name]
    assert [(int(r['correct']),int(r['complete'])) for r in rep]==expected
    assert all(r['exact_sets']==r['correct'] for r in rep)
rs=rows('analysis/rfc_pairs')
for prefix,method,n in [('RFC','strict',(5,2,1,0)),('RFC','recipient',(5,10,4,2)),('para','strict',(2,10,0,0)),('para','recipient',(0,11,0,2))]:
    xs=[r for r in rs if r['pair'].startswith(prefix) and r['method']==method]
    assert len(xs)==12 and (sum(r['original']=='SUPPORTED' for r in xs),sum(r['reversed']=='INSUFFICIENT' for r in xs),sum(int(r['both']) for r in xs),sum(r[k]=='ABSTAIN' for r in xs for k in ('original','reversed')))==n



# Distinguish incompatible duties on another action from spurious conflicts.
rv=rows('analysis/replay_views')
for model in ('Qwen items','Phi items'):
    subset=[v for v in rv if v['method']==model and v['mask']=='reference']
    assert len(subset)==192
    alerts=[v for v in subset if v['observed']=='CONFLICT']
    assert len(alerts)==60
    assert Counter((v['reference'],v['recomputed']) for v in alerts)=={
        ('CONFLICT','CONFLICT'):24, ('SUPPORTED','SUPPORTED'):24, ('INSUFFICIENT','SUPPORTED'):12}
    assert Counter(v['variant'] for v in subset if v['recovered']=='1')=={
        'swapped_roles_prohibition':12, 'add_irrelevant_prohibition':12,
        'add_wrong_action_prohibition':12}
    assert sum(int(v['lost']) for v in subset)==0
    control=[v for v in rv if v['method']==model and v['mask']=='all_negative']
    assert sum(int(v['recovered']) for v in control)==36
    assert Counter(v['reference'] for v in control if v['lost']=='1')=={'CONFLICT':24,'CONTRADICTED':24}

# Check the breakdown of the gain from constrained decoding in Phi.
def phi_records(config):
    return {r['case']:r for r in cases if r['run']==config and r['method']=='Phi items'}
free,fixed=phi_records('free'),phi_records('fixed')
assert len(free)==len(fixed)==192
assert Counter(x['variant'] for k,x in fixed.items() if x['correct']=='1' and free[k]['correct']=='0')=={
    'matching_obligation':32,'passive_equivalent':7,'add_matching_prohibition':17}
for method, counts in [('Qwen',{'CONTRADICTED':10,'SUPPORTED':2}),
                       ('Phi',{'CONTRADICTED':4,'SUPPORTED':7,'CONFLICT':1})]:
    for arm in ('free','fixed'):
        assert Counter(x['reversed'] for x in rs if x['method']==arm+' '+method+' direct')==counts
print('Manuscript checks passed.')

