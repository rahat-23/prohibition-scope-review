"""Check all affirmative transfer outputs, derive both diagnostics and verify the released tables."""
import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAT = HERE.parent / 'natural'
LABELS = dict(contradiction='CONTRADICTED', entailment='SUPPORTED', neutral='INSUFFICIENT')
POS, OPP, IRR, CON = 'SUPPORTED', 'CONTRADICTED', 'INSUFFICIENT', 'CONFLICT'


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest(x):
    if isinstance(x, str):
        x = x.encode('utf-8')
    return hashlib.sha256(x).hexdigest()


def rows(path, separator=','):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f,delimiter=separator))


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]


def collect(predictions, inputs):
    constraints = rows(HERE/'key.csv')
    plan = {r['pair']:r for r in rows(HERE/'duties.psv','|')}
    require(set(plan)=={f'T{i:02}' for i in range(1,13)}, 'Source pairs changed')
    require(len(constraints)==len({r['id'] for r in constraints})==72,'Require 72 distinct cases')
    expected = {r['id']:r for r in constraints}
    manifest = json.loads(Path(str(predictions)+'.manifest.json').read_text(encoding='utf-8'))
    settings = json.loads((NAT/'nli.jsonl.manifest.json').read_text(encoding='utf-8'))
    for field in ('model','revision','files_sha256','labels_in_logit_order','decision','map','order','batch_size'):
        require(manifest[field]==settings[field], 'Mismatch with original classifier '+field)
    require(manifest['map']==LABELS and manifest['n']==72 and manifest['truncated']==0,'Invalid manifest')
    require(digest((NAT/'infer_nli.py').read_bytes()) == manifest['script_sha256'], 'Wrong inference script')
    require(digest(predictions.read_bytes()) == manifest['output_sha256'], 'Prediction digest mismatch')
    saved = json.loads((HERE/'nli.jsonl.manifest.json').read_text(encoding='utf-8'))
    require(manifest['input_sha256']==saved['input_sha256'],'Wrong input digest')
    if inputs:
        require(digest(inputs.read_bytes())==manifest['input_sha256'],'Input set changed')
        data = read_jsonl(inputs)
        require([r['id'] for r in data]==sorted(expected),'Wrong input order')
        for j in data:
            k = expected[j['id']]
            require(set(j)=={'id','query','evidence'},'Unexpected fields in model input')
            require(digest(j['evidence'])==k['evidence_sha256'] and digest(j['query'])==k['query_sha256'],
                    'Text digest mismatch')
            require(digest(j['evidence'].replace('MUST NOT ','MUST '))==k['normalized_sha256'],
                    'Incorrect modal normalization')
            require(digest(j['query']+'\n'+j['evidence']+' clause')[:18]==j['id'],'Incorrect trial identity')
    preds = read_jsonl(predictions)
    require([x['id'] for x in preds]==sorted(expected),'Incomplete or duplicate model calls')
    group = {}
    for x in preds:
        scores = x['logits']
        require(set(scores)==set(LABELS) and all(math.isfinite(v) for v in scores.values()),'Invalid logits')
        name = max(LABELS,key=scores.get)
        require(x['nli_label']==name and x['verdict']==LABELS[name] and 0<x['tokens']<=512,'Argmax or length mismatch')
        k = expected[x['id']]
        pair, side, view = k['pair'], k['side'], int(k['view'])
        require(k['rfc']==plan[pair]['rfc'] and digest(plan[pair]['proposal_'+side])==k['query_sha256'],
                'Reference mismatch')
        trial = group.setdefault((pair,side),{})
        require(view in (0,1,2) and view not in trial,'Malformed triple')
        trial[view]=(k,LABELS[name])
    require(set(group)=={(p,s) for p in plan for s in 'ab'} and all(len(x)==3 for x in group.values()),
            'Wrong combination of source pairs, directions or views')
    require(len({x[0][0]['source_sha256'] for x in group.values()})==24,'Duplicate source sentence')
    return group


def combine(*labels):
    support, oppose = POS in labels, OPP in labels
    if support and oppose:
        return CON
    return POS if support else OPP if oppose else IRR


def score(group):
    old = {r['rfc'] for r in rows(NAT/'documents.csv') if int(r['accepted'])>0}
    details = []
    for (pair,side), trial in sorted(group.items()):
        d,b,c = [trial[i][0] for i in range(3)]
        other = group[(pair,'b' if side=='a' else 'a')]
        require(d['evidence_sha256']==d['source_sha256']==b['source_sha256']==c['source_sha256'],
                'Wrong reference sentence')
        require(b['evidence_sha256']==other[2][0]['evidence_sha256'] and c['evidence_sha256']==other[1][0]['evidence_sha256'],
                'Inconsistent partner')
        require(c['normalized_sha256']==other[0][0]['source_sha256'],'Wrong partner source')
        nli = tuple(trial[i][1] for i in range(3))
        # Diagnostic ceiling using the artificial construction with access to the
        # original positive. No query text enters this control.
        rule = (POS,)+tuple(OPP if x['normalized_sha256']==d['evidence_sha256'] else IRR for x in [b,c])
        require(rule==(POS,OPP,IRR),'Construction control failed')
        for method,(x,y,z) in [('nli',nli),('identity',rule)]:
            u,v,w = combine(x),combine(x,y),combine(x,z)
            details.append(dict(method=method, pair=pair, side=side, rfc=d['rfc'],
                                editions='shared' if d['rfc'] in old else 'additional',
                                positive=x, match=y, other=z, alone=u, aligned=v, compatible=w,
                                both=int((y,z)==(OPP,IRR)), complete=int((u,v,w)==(POS,CON,POS)),
                                exact=int((x,y,z)==(POS,OPP,IRR))))
    return details


def summarize(details):
    all_rows=[]
    for method in ('nli','identity'):
        for group in ('all','shared','additional'):
            records=[r for r in details if r['method']==method and group in ('all',r['editions'])]
            pairs={r['pair'] for r in records}
            def full(field):
                return sum(all(r[field] for r in records if r['pair']==k) for k in pairs)
            def count(key,v=1):
                return sum(r[key]==v for r in records)
            all_rows.append(dict(method=method, editions=group, documents=len({r['rfc'] for r in records}),
                                 duties=len(records), pairs=len(pairs), support=count('positive',POS),
                                 oppose=count('match',OPP), disregard=count('other',IRR),
                                 false_opposition=count('other',OPP), false_support=count('other',POS),
                                 both=count('both'), pairs_both=full('both'),
                                 true_conflict=count('aligned',CON), false_conflict=count('compatible',CON),
                                 preserved=sum(r['alone']==r['compatible']==POS for r in records),
                                 lost_to_conflict=sum(r['alone']==POS and r['compatible']==CON for r in records),
                                 triples=count('complete'), pairs_triples=full('complete'),
                                 exact=count('exact'), pairs_exact=full('exact')))
    return all_rows


def output(rows):
    buf = io.StringIO(newline='')
    writer=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode('utf-8')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--inputs',type=Path,help='Verify reconstructed model inputs')
    p.add_argument('--predictions',type=Path,default=HERE/'nli.jsonl',help='Optional fresh classifier output, with manifest')
    p.add_argument('--export',type=Path,help='Optional new directory for the derived CSVs')
    args=p.parse_args()
    details = score(collect(args.predictions,args.inputs))
    summary = summarize(details)
    files={'decisions.csv':output(details),'summary.csv':output(summary)}
    if args.export:
        args.export.mkdir(parents=True,exist_ok=False)
        for name,value in files.items():
            (args.export/name).write_bytes(value)
    print(files['summary.csv'].decode('utf8'),end='')
    for name,value in files.items():
        require((HERE/name).read_bytes()==value,'Result differs from archive: '+name)
    print('Transfer checks passed. All counts verified from 72 saved logit vectors.')


if __name__=='__main__':
    main()
