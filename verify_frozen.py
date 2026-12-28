"""Recompute test-set counts and exploratory parser results from archived predictions."""
import json
import re
import zipfile
from collections import defaultdict, Counter
from pathlib import Path

folder = Path(__file__).parent
from frozen import study, read_rows, model_calls
_, gold = study()
predictions = read_rows('predictions')
calls = defaultdict(list)
for r in model_calls():
    calls[r['method_id'], r['case_id']].append(r)

def exploratory(records, direct):
    votes = set()
    for record in records:
        hits = set(record['label_hits'].split())
        if len(hits) != 1:
            return 'INVALID'
        votes.update(hits)
    if direct:
        return votes.pop()
    if {'SUPPORT','OPPOSE'} <= votes:
        return 'CONFLICT'
    if 'SUPPORT' in votes:
        return 'SUPPORTED'
    if 'OPPOSE' in votes:
        return 'CONTRADICTED'
    return 'INSUFFICIENT'

for method in sorted({p['method_id'] for p in predictions}):
    rows = [p for p in predictions if p['method_id'] == method and p['case_id'] in gold]
    assert len({p['case_id'] for p in rows}) == len(rows) == 192
    bases = defaultdict(list)
    counts = Counter()
    for row in rows:
        cid = row['case_id']
        ref = gold[cid]
        correct = row['predicted_status'] == ref['expected_status']
        counts['strict'] += correct
        bases[ref['family'], ref['base_id']].append(correct)
        if method.endswith(('/direct_status','/itemwise')):
            value = exploratory(calls[method,cid], method.endswith('/direct_status'))
            counts['exploratory'] += value == ref['expected_status']
            counts['unparsed'] += value == 'INVALID'
    assert len(bases) == 48 and all(len(v)==4 for v in bases.values())
    print(method, dict(counts), 'complete bases by family', dict(Counter(f for (f,b),v in bases.items() if all(v))))
