"""Reconstruct the three-view prohibition test after analyze.py (Python 3.10+).

This retrospective comparison uses three of the four views in each action
and evidence-change scenario. It introduces no additional observations.
The positive clause, including its ID, must be identical across the three
views. The two negative clauses have different IDs. Their relative position
may also change, so pass rates are provided by order as a sensitivity check.
"""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

if not __debug__:
    raise RuntimeError("Run without -O")
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
parser.add_argument("--out", type=Path, default=None)
args = parser.parse_args()
root = args.root
out = args.out or root / "analysis"
out.mkdir(parents=True, exist_ok=True)
from frozen import study
cases, gold = study()
assert len(gold) == len(cases) == 192
with (root / "analysis/cases.csv").open(encoding="utf-8", newline="") as f:
    predictions = defaultdict(dict)
    for r in csv.DictReader(f):
        assert r["gold"] == gold[r["case"]]["expected_status"]
        predictions[r["run"],r["method"]][r["case"]] = r["pred"]

s, f = "SUPPORTED", "CONFLICT"
families = {"action_binding": ("action", "add_wrong_action_prohibition"),
            "evidence_change": ("roles", "add_irrelevant_prohibition")}
bases = defaultdict(dict)
for cid, g in gold.items():
    if g["family"] in families:
        bases[g["base_id"]][g["variant"]] = cid
assert len(bases) == 24
triples, actions = [], Counter()
for base, d in sorted(bases.items()):
    first = d["matching_obligation"]
    change, variant = families[gold[first]["family"]]
    match, other = d["add_matching_prohibition"], d[variant]
    ids = [first, match, other]
    assert [gold[i]["expected_status"] for i in ids] == [s, f, s]
    assert len({cases[i]["query"] for i in ids}) == 1
    assert len(cases[first]["evidence"]) == 1
    positive = cases[first]["evidence"][0]
    assert gold[first]["supporting_ids"] == [positive["id"]]
    positions, neg_ids = [], []
    for i in [match, other]:
        ev = cases[i]["evidence"]
        assert len(ev) == 2 and positive in ev
        pos = ev.index(positive)
        positions.append(pos)
        assert gold[i]["supporting_ids"] == [positive["id"]]
        neg_ids.append(ev[1-pos]["id"])
        neg = next(x for x in gold[i]["formal_evidence"] if x["id"] == neg_ids[-1])
        assert neg["polarity"] == -1
        q, e = gold[i]["formal_query"], neg["fields"]
        diff = {k for k in q if q[k] != e[k]}
        if i == match:
            assert not diff
        elif change == "roles":
            assert diff == {"sender","recipient"}
            assert (e["sender"], e["recipient"]) == (q["recipient"], q["sender"])
        else:
            assert diff == {"action"}
            actions[q["action"], e["action"]] += 1
    assert neg_ids[0] != neg_ids[1]
    triples.append(dict(base=base, change=change, same_order=int(positions[0]==positions[1]),
                        alone=first, matched=match, other=other))
assert actions == {("deliver","transmit"): 7, ("transmit","deliver"): 5}
assert Counter((t["change"],t["same_order"]) for t in triples) == {
    ("roles",1):4, ("roles",0):8, ("action",1):5, ("action",0):7}
details, summary = [], []
for (run, method), pred in sorted(predictions.items()):
    assert set(pred) == set(gold)
    results = []
    for t in triples:
        seq = [pred[t[k]] for k in ("alone","matched","other")]
        a, b, c = seq
        row = dict(run=run, method=method, **t, verdict_alone=a, verdict_matched=b,
                   verdict_other=c, complete=int(seq == [s,f,s]))
        results.append(row)
    details.extend(results)
    row = dict(run=run, method=method, n=len(results),
               initial_support=sum(r["verdict_alone"]==s for r in results),
               genuine_conflict=sum(r["verdict_matched"]==f for r in results),
               support_preserved=sum(r["verdict_alone"]==r["verdict_other"]==s for r in results),
               complete=sum(r["complete"] for r in results),
               complete_same_order_9=sum(r["complete"] for r in results if r["same_order"]),
               complete_changed_order_15=sum(r["complete"] for r in results if not r["same_order"]))
    summary.append(row)
expected = {
    ("initial","strict_token"):(24,24,12,12,5,7),
    ("fixed","Qwen direct"):(24,0,0,0,0,0),
    ("fixed","Qwen items"):(24,24,0,0,0,0),
    ("fixed","Phi direct"):(24,21,4,2,0,2),
    ("fixed","Phi items"):(24,24,0,0,0,0),
    ("posthoc","polarity_only"):(24,24,0,0,0,0),
    ("posthoc","recipient"):(24,24,24,24,9,15),
}
assert expected.keys() <= predictions.keys()
for row in summary:
    key = row["run"],row["method"]
    if key in expected:
        assert tuple(list(row.values())[3:]) == expected[key]
        print(*row.values())
for name, rows in [("addition_views",details), ("addition_summary",summary)]:
    with (out / (name+".csv")).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
