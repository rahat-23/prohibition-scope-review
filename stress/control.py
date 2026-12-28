"""Post hoc surface control. No access to component names, state codes or labels at prediction time."""
from pathlib import Path
from collections import Counter,defaultdict
import json,csv,re
from generate import csv_bytes
import sys
ROOT=Path(__file__).resolve().parent
def tok(text):
    return set(re.findall('[a-z0-9]+',text.lower()))
def covers(prompt):
    return int((tok(prompt['evidence'])-{'not'})<=tok(prompt['query']))
def main():
    predictions={q['id']:covers(q) for q in map(json.loads,(ROOT/'inputs.jsonl').read_text().splitlines())}
    with (ROOT/'key.csv').open() as f:cases=list(csv.DictReader(f))
    counts=defaultdict(Counter)
    duty=defaultdict(list)
    for r in cases:
        truth=r['gold']
        est=''.join(str(predictions[r[k]]) for k in 'AB')
        ok=int(('1' in est)==('1' in truth))
        for k in (truth,'all'):
            counts[k].update(total=1,any_correct=ok,set_correct=int(est==truth))
        duty[r['frame'],r['state']].append(ok)
    out=csv_bytes([dict(cell=k,**dict(c)) for k,c in sorted(counts.items())])
    assert (counts['all']['any_correct'],counts['all']['set_correct'],sum(map(all,duty.values())))==(336,240,24)
    if sys.argv[1:]==['--write']:
        with (ROOT/'control.csv').open('xb') as f:f.write(out)
    assert out==(ROOT/'control.csv').read_bytes()
    print(out.decode(), "Complete duties for the binary control:",sum(map(all,duty.values())))
if __name__=='__main__':main()

