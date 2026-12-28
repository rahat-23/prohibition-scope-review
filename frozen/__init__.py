"""Recreate the synthetic test cases and load the model decision tables."""
import csv
import json
from pathlib import Path
from functools import lru_cache
from .benchmark_v3 import generate

HERE = Path(__file__).resolve().parent
PROTOCOL = json.loads((HERE/'protocol.json').read_text(encoding='utf-8'))

@lru_cache(maxsize=1)
def study():
    """Compute the test inputs and reference key in memory from the published seed."""
    data = generate(seed=PROTOCOL['seed'], dev_worlds=2, test_worlds=12)
    assert data['protocol']['public_sha256'] == PROTOCOL['public_sha256']
    assert data['protocol']['private_sha256'] == PROTOCOL['labels_sha256']
    def test(name):
        return {r['case_id']:r for r in data[name] if r['split']=='test'}
    cases, key = test('public_cases'), test('private_labels')
    assert len(cases)==192 and cases.keys()==key.keys()
    return cases, key

def read_rows(name):
    with (HERE/(name+'.csv')).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))

def model_calls():
    rows=read_rows('decisions')
    assert len(rows)==864
    for r in rows:
        r['valid']=r['exact']=='1'
        r['evidence_id']=r['evidence_id'] or None
        hits=r['label_hits'].split()
        allowed = {'SUPPORT','OPPOSE','IRRELEVANT'} if r['arm']=='itemwise' else {'SUPPORTED','CONTRADICTED','CONFLICT','INSUFFICIENT'}
        assert r['exact'] in ('0','1') and set(hits)<=allowed
        if r['valid']:
            assert hits==[r['prediction']]
        else:
            assert r['prediction']=='INVALID'
    return rows

def exact_decision(row):
    """Use the exact-match indicator and label hits for FP16, original strings for FP32."""
    if 'exact' in row:
        return row['label_hits'] if row['exact']=='1' else 'INVALID'
    return row['raw_output'].strip()
