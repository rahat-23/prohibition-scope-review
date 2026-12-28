"""Post-hoc clause-level audit using only archived model calls.

Place beside the frozen/ and paired/ directories. Run with Python 3.9+
without optimization. No network, model invocation or third-party packages.
Exports two CSV files in the adjacent clause_audit/ directory. A distinct
prompt means a unique system + user message sequence, including clause ID.
Grouping uses the recorded SHA-256 after reconstructing its input. Equal
prompts must agree in expected relation and predicted label. These are
descriptive sensitivity counts within the same authored examples.
"""
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
if not __debug__:
    raise RuntimeError("Run without -O so that validation checks are active.")


def canonical(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def read_data():
    from frozen import study, model_calls, PROTOCOL
    public, gold = study()
    prompts = PROTOCOL["prompts"]
    groups = defaultdict(list)
    for r in model_calls():
        if r["arm"] == "itemwise" and r["case_id"] in gold:
            groups["frozen", r["method_id"]].append(r)
    with ZipFile(ROOT / "paired/Paired_Decoding_FP32_Results.zip") as z:
        protocol = json.loads(z.read("protocol.json"))
        assert all(protocol[k] == v for k, v in prompts.items())
        for f in z.namelist():
            if f.startswith("controlled/") and "/calls/" in f and f.endswith(".json"):
                r = json.loads(z.read(f))
                if r["arm"] == "itemwise":
                    run = {"original": "FP32 unrestricted", "label_constrained_v3": "FP32 constrained"}[f.split("/")[1]]
                    groups[run, r["method_id"]].append(r)
    assert set(gold) == set(public) and len(public) == 192 and len(groups) == 6
    return gold, public, prompts, groups


def validate(call, item, query, prompts):
    payload = {"query": query, "evidence": item}
    messages = [{"role": "system", "content": prompts["system"]},
                {"role": "user", "content": prompts["itemwise"] + "\nINPUT:\n" + canonical(payload)}]
    sha = hashlib.sha256(canonical(messages).encode()).hexdigest()
    assert sha == call["messages_sha"]
    from frozen import exact_decision
    parsed = exact_decision(call)
    if parsed not in {"SUPPORT", "OPPOSE", "IRRELEVANT"}:
        parsed = "INVALID"
    assert call["prediction"] == parsed and call["valid"] == (parsed != "INVALID")
    return sha, parsed


def export(rows, name):
    out = ROOT / "clause_audit"
    out.mkdir(exist_ok=True)
    with (out / name).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    gold, public, prompts, groups = read_data()
    expected = {(cid, a["id"]) for cid, case in public.items() for a in case["evidence"]}
    assert len(expected) == 240
    detail, summary = [], []
    for (run, model), calls in sorted(groups.items()):
        assert len(calls) == len(expected) and {(r["case_id"], r["evidence_id"]) for r in calls} == expected
        seen = {}
        counts = defaultdict(Counter)
        for r in sorted(calls, key=lambda rec: (rec["case_id"], rec["evidence_id"])):
            cid, eid = r["case_id"], r["evidence_id"]
            ref, case = gold[cid], public[cid]
            item = next(a for a in case["evidence"] if a["id"] == eid)
            sha, pred = validate(r, item, case["query"], prompts)
            atom = next(a for a in ref["formal_evidence"] if a["id"] == eid)
            diff = tuple(sorted(k for k, v in atom["fields"].items() if v != ref["formal_query"][k]))
            change = {(): "applicable", ("recipient", "sender"): "reversed roles",
                      ("condition",): "wrong condition", ("action",): "wrong action"}[diff]
            sign = "required" if atom["polarity"] == 1 else "prohibited"
            truth = "IRRELEVANT" if diff else ("SUPPORT" if atom["polarity"] == 1 else "OPPOSE")
            assert (eid in ref["supporting_ids"]) == (truth == "SUPPORT")
            assert (eid in ref["opposing_ids"]) == (truth == "OPPOSE")
            identity = (change, sign, truth, pred)
            first = sha not in seen
            if first:
                seen[sha] = identity
                counts["distinct prompts", change, sign, truth][pred] += 1
            else:
                assert seen[sha] == identity
            counts["all calls", change, sign, truth][pred] += 1
            detail.append(dict(run=run, model=model, case=cid, world=ref["world_id"], base=ref["base_id"],
                               variant=ref["variant"], clause=eid, prompt_sha256=sha, first_occurrence=int(first),
                               scope=change, polarity=sign, expected=truth, predicted=pred))
        assert len(seen) == 180
        for (unit, change, sign, truth), outcomes in sorted(counts.items()):
            summary.append(dict(run=run, model=model, unit=unit, scope=change, polarity=sign,
                                expected=truth, n=sum(outcomes.values()), correct=outcomes[truth],
                                support=outcomes["SUPPORT"], oppose=outcomes["OPPOSE"],
                                irrelevant=outcomes["IRRELEVANT"], invalid=outcomes["INVALID"]))
        for unit in ("all calls", "distinct prompts"):
            rows = [row for row in summary if row["run"] == run and row["model"] == model and row["unit"] == unit]
            scores = []
            for title, filt in (("applicable", lambda r: r["scope"] == "applicable"),
                                ("irrelevant", lambda r: r["expected"] == "IRRELEVANT"),
                                ("irrelevant prohibitions", lambda r: r["expected"] == "IRRELEVANT" and r["polarity"] == "prohibited")):
                selected = list(filter(filt, rows))
                scores.append(f"{title} correct {sum(x['correct'] for x in selected)}/{sum(x['n'] for x in selected)}")
            print(run, model, unit, *scores, sep=" | ")
    export(detail, "clause_calls.csv")
    export(summary, "clause_summary.csv")


if __name__ == "__main__":
    main()
