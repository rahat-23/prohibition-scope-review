"""Offline case-level checks. Run with Python 3 from any directory."""
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
from zipfile import ZipFile
from matcher import predict

root = Path(__file__).resolve().parent
def read_csv(path):
    with (root / path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))

from frozen import study
stimuli, answers = study()
cases = list(stimuli.values())
labels = list(answers.values())
gold = {r["case_id"]: r["expected_status"] for r in labels}
test_ids = {r["case_id"] for r in labels if r["split"] == "test"}
assert len(test_ids) == 192
for flag, expected_counts in [(False,(154,12)), (True,(190,46))]:
    bases = defaultdict(list)
    for r in cases:
        if r["case_id"] in test_ids:
            result = predict(r["query"], r["evidence"], flag)
            bases[r["base_id"]].append(result == gold[r["case_id"]])
    assert len(bases) == 48 and all(len(v) == 4 for v in bases.values())
    assert (sum(map(sum,bases.values())),sum(map(all,bases.values()))) == expected_counts

refs = json.loads((root / "probes/protocol/reference.json").read_text(encoding="utf-8"))
external = {r["pair"]+"-"+direction: r["expected_"+direction] for r in refs for direction in ["original","reversed"]}
gold.update(external)
with ZipFile(root / "paired/Paired_Decoding_FP32_Results.zip") as z:
    assert z.testzip() is None
    rows = defaultdict(dict)
    for path in z.namelist():
        if "/cases/" not in path or not path.endswith(".json"):
            continue
        dataset, mode = path.split("/")[:2]
        r = json.loads(z.read(path))
        model, arm = r["method_id"].rsplit("/",1)
        mode = "original" if mode == "original" else "label_constrained"
        records = rows[model,dataset,arm,mode]
        assert r["case_id"] not in records
        records[r["case_id"]] = (r["predicted_status"], r["valid"])
    summary = json.loads(z.read("summary.json"))
    assert len(summary) == len(rows) == 12
    for s in summary:
        k = tuple(s[field] for field in ("model","dataset","arm","mode"))
        records = rows[k]
        assert set(records) == (test_ids if s["dataset"]=="controlled" else set(external))
        correct = sum(v and pred==gold[i] for i,(pred,v) in records.items())
        invalid = sum(not v for _,v in records.values())
        assert (correct,len(records)-correct-invalid,invalid) == (s["correct"],s["valid_wrong"],s["invalid"])
        if s["mode"]=="original":
            constrained = rows[(*k[:3],"label_constrained")]
            changed = {i for i in records if records[i] != constrained[i]}
            if "Phi" in k[0] and k[2]=="itemwise":
                assert len(changed)==95 and all(not records[i][1] and constrained[i][1] for i in changed)
                assert sum(constrained[i][0]==gold[i] for i in changed)==56
            else:
                assert not changed
        print(*k, correct, len(records)-correct-invalid, invalid)

fresh=json.loads((root/"fresh/input.json").read_text())
saved={r["query"]:r for r in read_csv("fresh/Fresh_RFC_Pilot.csv")}
assert len(saved)==24
for flag, method in [(False,"strict"),(True,"recipient")]:
    counts=Counter()
    for pair in fresh:
        correct=[]
        for direction in ("supported","reversed"):
            q=pair[direction]
            prediction=predict(q,[{"text":pair["evidence"]}],flag)
            ref="SUPPORTED" if direction=="supported" else "INSUFFICIENT"
            assert ref==saved[q]["expected"]
            assert prediction==saved[q][method]
            correct.append(prediction==ref)
            counts[direction]+=prediction==ref
            counts["abstain"]+=prediction=="ABSTAIN"
        counts["both"]+=all(correct)
    assert [counts[k] for k in ("supported","reversed","both","abstain")] == ([0,11,0,2] if flag else [2,10,0,0])
    print(method, counts)
print("All case-level checks passed.")
