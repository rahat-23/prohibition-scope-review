"""Verify the 72 paraphrased duty–prohibition comparisons.

Standard library only. The public check starts with grouped counts. To check
the original private workbooks, supply --workbooks A.xlsx B.xlsx and install
openpyxl. This optional route emits no individual decisions or comments.
"""
import argparse
from pathlib import Path
import csv
from collections import Counter, defaultdict
import hashlib
import json
from fractions import Fraction

HERE=Path(__file__).resolve().parent
NAT=HERE.parent/'natural'
FIELDS=['reference','verdict_A','verdict_B','context_A','context_B']
LABELS={'SUPPORTED','CONTRADICTED','INSUFFICIENT','CONFLICT'}
FLAGS={'YES','NO'}

def check(ok, msg):
    if not ok: raise ValueError(msg)

def tab(path):
    with path.open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))

def digest(text):return hashlib.sha256(text.encode('utf-8')).hexdigest()

def source_rows():
    rows=[r for r in tab(NAT/'key.csv') if r['wording']=='paraphrase' and r['kind'] in {'own','cross'}]
    check(len(rows)==len({r['id'] for r in rows})==72,'Expected 72 distinct input records')
    check(len({r['anchor'] for r in rows})==36 and len({r['pair'] for r in rows})==18,'Incorrect units')
    check(Counter(r['expected'] for r in rows)=={'CONTRADICTED':36,'INSUFFICIENT':36},'Unexpected key')
    return {r['id']:r for r in rows}

def private(files,rows):
    from openpyxl import load_workbook
    lookup={(r['query_sha256'],r['evidence_sha256']):i for i,r in rows.items()}
    check(len(lookup)==72,'Duplicate text pair')
    tabulations=[]
    for code,filename in zip('AB',files):
        book=load_workbook(filename,read_only=True,data_only=False)
        sheet=book['Review']
        entries={}
        check(sheet['C5'].value==code,'Check assigned code')
        for record in sheet.iter_rows(min_row=8,min_col=2,max_col=7,values_only=True):
            if not any(x is not None for x in record): continue
            index,passage,query,label,reason,context=record
            check(index not in entries and isinstance(index,str),'Missing or repeated review identifier')
            check(isinstance(passage,str) and isinstance(query,str),'Missing comparison text')
            i=lookup.get((digest(query),digest(passage)))
            check(i is not None,'Text differs from archived input')
            check(label in LABELS and context in FLAGS,'Unexpected label or context answer')
            check(isinstance(reason,str) and reason.strip() and not reason.startswith('='),'Missing written justification')
            entries[index]=(i,label,context)
        book.close()
        check(set(entries)=={f'V{n:02}' for n in range(1,73)},'Incorrect review IDs')
        check({v[0] for v in entries.values()}==set(rows),'Incorrect coverage')
        tabulations.append(entries)
    a,b=tabulations
    counts=Counter()
    for index,(i,y,flag) in a.items():
        j,z,g=b[index]
        check(i==j,'Different inputs linked to same review ID')
        counts[rows[i]['expected'],y,z,flag,g]+=1
    return counts

def grouped():
    counts=Counter()
    for r in tab(HERE/'grouped.csv'):
        key=tuple(r[f] for f in FIELDS)
        n=int(r['count'])
        check(n>0 and key not in counts and set(key[:3])<=LABELS and set(key[3:])<=FLAGS,'Bad grouped row')
        counts[key]=n
    return counts

def agreement(counts,i,j):
    n=sum(counts.values())
    left,right=Counter(),Counter()
    equal=0
    for k,f in counts.items():
        left[k[i]]+=f
        right[k[j]]+=f
        if k[i]==k[j]:equal+=f
    observed=Fraction(equal,n)
    expected=Fraction(sum(v*right[x] for x,v in left.items()),n*n)
    kappa=(observed-expected)/(1-expected) if expected!=1 else None
    return equal,n,observed,expected,kappa

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workbooks',type=Path,nargs=2,metavar=('A','B'))
    parser.add_argument('--export',type=Path,help='Write grouped counts from private workbooks to a new file')
    args=parser.parse_args()
    rows=source_rows()
    if args.export:
        check(args.workbooks is not None,'--export needs the two original workbooks')
        own=private(args.workbooks,rows)
        with args.export.open('x',encoding='utf8',newline='') as f:
            w=csv.writer(f,lineterminator='\n')
            w.writerow(FIELDS+['count'])
            for k,v in sorted(own.items()): w.writerow([*k,v])
        return
    counts=grouped()
    if args.workbooks:
        check(private(args.workbooks,rows)==counts,'Original returns differ from supplied aggregates')
        print('The private returns reproduce the grouped counts.')
    ref=Counter()
    for k,v in counts.items():ref[k[0]]+=v
    check(ref==Counter(r['expected'] for r in rows.values()),'Reference counts do not match')
    for name,i,j in [('Verdict A vs B',1,2),('A vs key',1,0),('B vs key',2,0),('Context A vs B',3,4)]:
        agree,n,po,pe,k=agreement(counts,i,j)
        print(f'{name}: {agree}/{n}, observed={float(po):.3f}, expected={float(pe):.3f}, kappa={float(k):.3f}')
        check((agree,n,pe,k)==(72 if i!=3 else 36,72,Fraction(1,2),1 if i!=3 else 0),'Unexpected agreement')
    check(all(k[1]==k[2]==k[0] for k in counts),'A changed key needs a new analysis')
    check(all(k[3]=='NO' and (k[4]=='YES')==(k[0]=='INSUFFICIENT') for k in counts),'Unexpected flags')
    # Each rating source agrees with the construction key on every item.
    # Hence replacing the key by either set of verdicts preserves every score.
    paired_hits={}
    objections={}
    for model in ['nli','qwen']:
        calls=[json.loads(x) for x in (NAT/(model+'.jsonl')).read_text().splitlines()]
        pred={r['id']:r['verdict'] for r in calls if r['id'] in rows}
        check(len(pred)==sum(r['id'] in rows for r in calls)==72,'Incomplete prediction set')
        by_duty=defaultdict(list)
        by_pair=defaultdict(list)
        for i,row in rows.items():
            correct=pred[i]==row['expected']
            by_duty[row['anchor']].append(correct)
            by_pair[row['pair']].append(correct)
        check(all(len(t)==2 for t in by_duty.values()) and all(len(t)==4 for t in by_pair.values()),'Broken pairs')
        totals=(sum(sum(t) for t in by_duty.values()),sum(map(all,by_duty.values())),sum(map(all,by_pair.values())))
        paired_hits[model]={q for q,h in by_duty.items() if all(h)}
        objections[model]={r['anchor'] for i,r in rows.items() if r['kind']=='cross' and pred[i]=='CONTRADICTED'}
        saved=next(r for r in tab(NAT/'results/scores.csv') if r['wording']=='paraphrase' and r['method']==model)
        check(totals==(int(saved['oppose'])+int(saved['disregard']),int(saved['both']),int(saved['full_pairs'])),'Score mismatch')
        print(f'{model}: correct decisions {totals[0]}/72, duties {totals[1]}/36, source pairs {totals[2]}/18')
    # Post hoc overlap, always aligned by the same duty (anchor).
    a,b=paired_hits['nli'],paired_hits['qwen']
    n=(len(a & b),len(a-b),len(b-a),len(by_duty.keys()-(a|b)))
    check(n==(10,6,3,17),'Unexpected overlap of model successes')
    print('Both correct on both clauses, DeBERTa only, Qwen only, neither:',*n)
    common=objections['nli'] & objections['qwen']
    freq=Counter(r['rfc'] for r in rows.values() if r['kind']=='cross' and r['anchor'] in common)
    check(freq=={'6121':6,'4918':3,'7950':3,'9114':1} and len(common)==13,'Unexpected shared objections')
    print('Shared erroneous objections by RFC:',len(common),dict(sorted(freq.items())))
    print('All review72 checks passed.')
if __name__=='__main__':main()

