"""Check the controlled NLI scorer against results for two earlier clause-level models."""
from pathlib import Path
import argparse
import csv

from score import ROOT, aggregate, check, read_test, score


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=ROOT)
    root = parser.parse_args().root

    def read(name):
        with (root / (name + ".csv")).open(encoding="utf8",newline="") as f:
            return list(csv.DictReader(f))

    gold = read_test(root, "reference")
    public = read_test(root, "inputs/public_cases")
    metrics = {
        "methods":"correct invalid macro_F1 complete paired_views singletons both nonempty empty agreement_polarity",
        "addition_summary":"n initial_support genuine_conflict support_preserved complete",
        "replay":"mask changed correct exact_sets complete",
    }
    for model in ["Qwen", "Phi"]:
        calls = [r for r in read("clause_audit/clause_calls")
                 if model in r["model"] and r["run"]=="FP32 constrained"]
        decisions = {x["case"]+"/"+x["clause"]:x["predicted"] for x in calls}
        check(len(calls)==len(decisions)==240, "Missing reference calls")
        records = {}
        pred, polarity = aggregate(public, gold, decisions, records.__setitem__)
        score(public, gold, pred, polarity, records.__setitem__)
        for filename, fields in metrics.items():
            rows = [r for r in read("analysis/"+filename)
                    if r["run"]=="fixed" and r["method"]==model+" items"]
            check(len(rows)==(3 if filename=="replay" else 1), "Unexpected reference summary")
            for r, v in zip(rows, records[filename]):
                check(all(str(v[k])==r[k] for k in fields.split()), f"Mismatch for {model} {filename}")
        reference={r["case"]:r["pred"] for r in read("analysis/cases")
                   if r["run"]=="fixed" and r["method"]==model+" items"}
        check(pred==reference, f"Per-view predictions differ for {model}")
        triples={r["base"]:r for r in read("analysis/addition_views")
                 if r["run"]=="fixed" and r["method"]==model+" items"}
        check(len(triples)==24 and all(all(str(r[k])==triples[r["base"]][k] for k in
              ["change","same_order","alone","matched","other","verdict_alone","verdict_matched","verdict_other","complete"])
              for r in records["addition_views"]), f"Triple-level mismatch for {model}")
        print(model, "aggregation, triples, paired views and all three replay summaries agree.")


if __name__ == "__main__":
    main()
