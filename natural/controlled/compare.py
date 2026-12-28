"""Compare the raw and declarative query frames after running score.py twice."""
import argparse
import csv
from collections import Counter
from pathlib import Path
from build import HERE, ROOT, read_test, inputs
from declarative import transform
from score import S,check,sets,verdict

def read(group,name,key):
    with (HERE/group/(name+".csv")).open(encoding="utf8",newline="") as f:
        rows=list(csv.DictReader(f))
    indexed={r[key]:r for r in rows}
    check(len(rows)==len(indexed),f"Duplicate {key}")
    return indexed

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=ROOT)
    args=parser.parse_args()
    public=read_test(args.root,"inputs/public_cases")
    old=inputs(public)
    new=transform(old)
    check(all(a['id']==b['id'] and a['evidence']==b['evidence'] and a['query']!=b['query']
              for a,b in zip(old,new)), "Unexpected rewrite")
    original=read("results","cases","case")
    changed=read("results_declarative","cases","case")
    check(set(public)==set(original)==set(changed),"Missing views")
    for k,x in original.items():
        y=changed[k]
        check(all(x[q]==y[q] for q in ('template','world','variant','gold','family','base','pair_id')),
              "View grouping mismatch")
    frames=[('all',list(public))]+[(f,[k for k,r in original.items() if r['template']==f]) for f in ('Assess','Does')]
    paired=[]
    for frame,ids in frames:
        counts=Counter((int(original[i]['correct']),int(changed[i]['correct'])) for i in ids)
        paired.append(dict(frame=frame,views=len(ids),both_correct=counts[1,1],
                           raw_only=counts[1,0],declarative_only=counts[0,1],neither_correct=counts[0,0],
                           changed_verdict=sum(original[i]['pred']!=changed[i]['pred'] for i in ids)))
    diagnostics=[]
    for group in ("results","results_declarative"):
        triples=read(group,"addition_views","base")
        check(len(triples)==24,"Triples not complete")
        with (HERE/group/"clause_calls.csv").open(encoding="utf8",newline="") as f:
            calls=list(csv.DictReader(f))
        by_case={}
        for r in calls:
            by_case.setdefault(r["case"],{})[r["clause"]]=r
        for base,t in triples.items():
            d=by_case[t["other"]]
            check(len(d)==2,"Expected one duty and one prohibition")
            relations={row["expected"]:row["predicted"] for row in d.values()}
            check(set(relations)=={"SUPPORT","IRRELEVANT"},"Unexpected target")
            observed=verdict(*sets({k:r["predicted"] for k,r in d.items()}))
            check(observed==t['verdict_other'],"Inconsistent compatible addition")
            diagnostics.append(dict(query_form=group,base=base,frame=t['template'],change=t['change'],
                                 duty=relations["SUPPORT"],prohibition=relations["IRRELEVANT"],compatible_verdict=observed,
                                 preserved=int(t["verdict_alone"]==observed==S),
                                 correct_clause_labels=int(all(k==v for k,v in relations.items()))))
    for name,data in [('paired_frames',paired),('compatible_clauses',diagnostics)]:
        with (HERE/(name+".csv")).open('w',encoding='utf8',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(data[0]))
            writer.writeheader()
            writer.writerows(data)
    print('Paired views', paired)
    print('Preservation by clause decisions',Counter((d['query_form'],d['duty'],d['prohibition'])
                                                for d in diagnostics if d['preserved']))
if __name__=='__main__':main()
