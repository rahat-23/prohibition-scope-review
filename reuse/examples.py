"""Check the scorer with two archived constrained FP32 runs, without inference."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from three_views import ROOT, load, read_predictions, scores, write_rows

EXAMPLES = {
    "Qwen/Qwen2.5-7B-Instruct/itemwise": ("qwen_items.jsonl", (24, 24, 0, 0, 48)),
    "microsoft/Phi-3.5-mini-instruct/direct_status": ("phi_direct.jsonl", (24, 21, 4, 2, 49)),
}


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def test_validation(public, triples, expected):
    rows = [{"id": x["id"], "verdict": "SUPPORTED"} for x in public]
    synthetic = {x["id"]: "SUPPORTED" for x in public}
    synthetic[triples[0][1][0]] = "ABSTAIN"
    output = scores(triples, synthetic)["all"]
    check(output["support_preserved"] == 23 and output["other_prohibition_supported"] == 24,
          "Preservation requires recognizing the original duty")
    with TemporaryDirectory() as tmp:
        for name, data in [
            ("missing", rows[:-1]),
            ("duplicate", rows + rows[:1]),
            ("unknown", rows[:-1] + [{"id": "unknown", "verdict": "CONFLICT"}]),
        ]:
            path = Path(tmp) / name
            write_rows(path, data)
            try:
                read_predictions(path, expected)
            except ValueError as err:
                check(name in str(err).lower(), str(err))
            else:
                raise RuntimeError(f"Accepted {name} IDs")
        path = Path(tmp) / "invalid"
        rows[0]["verdict"] = "ABSTAIN"
        rows[1]["verdict"] = "supported"
        rows[2]["verdict"] = None
        del rows[3]["verdict"]
        write_rows(path, rows)
        result = scores(triples, read_predictions(path, expected))["all"]
        check(result["abstentions"] == 1 and result["invalid_other"] == 3
              and result["views"] == 72, "Incorrect handling of malformed verdicts")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("destination", type=Path, help="a new folder for example predictions")
    args = parser.parse_args()
    public, triples, mapping = load(args.root)
    expected = set(mapping.values())
    test_validation(public, triples, expected)
    predictions = {k: {} for k in EXAMPLES}
    with ZipFile(args.root / "paired/Paired_Decoding_FP32_Results.zip") as z:
        for name in z.namelist():
            if not name.startswith("controlled/label_constrained_v3/cases/") or not name.endswith(".json"):
                continue
            case = json.loads(z.read(name))
            model, cid = case["method_id"], case["case_id"]
            if model in EXAMPLES and cid in mapping:
                check(mapping[cid] not in predictions[model], "Duplicate archived case")
                predictions[model][mapping[cid]] = case["predicted_status"]
    args.destination.mkdir(parents=True, exist_ok=False)
    for model, (name, target) in EXAMPLES.items():
        path = args.destination / name
        rows = [{"id": x["id"], "verdict": predictions[model][x["id"]]} for x in public]
        write_rows(path, rows)
        result = scores(triples, read_predictions(path, expected))["all"]
        got = tuple(result[k] for k in ("duty_alone_supported", "matching_prohibition_conflict",
                                        "other_prohibition_supported", "all_three_correct", "correct_views"))
        check(got == target, f"{model} returned {got}, expected {target}")
        print(f"{name}  {result['all_three_correct']}/24 triples, {result['correct_views']}/72 views")
    print("Missing, duplicate, unknown, abstaining and malformed responses checked.")


if __name__ == "__main__":
    main()
