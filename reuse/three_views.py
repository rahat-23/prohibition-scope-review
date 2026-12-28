"""Export 72 evaluation inputs or score a new reviewer's verdicts. Python 3.10+."""
import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
LABELS = {"SUPPORTED", "CONTRADICTED", "CONFLICT", "INSUFFICIENT"}
TARGET = ("SUPPORTED", "CONFLICT", "SUPPORTED")
VARIANTS = {
    "action_binding": ("action", "add_wrong_action_prohibition"),
    "evidence_change": ("roles", "add_irrelevant_prohibition"),
}


def digest(prefix, case_id):
    """Use two independent deterministic orderings for IDs and presentation."""
    return hashlib.sha256((prefix + "/" + case_id).encode("utf-8")).hexdigest()


def load(root):
    """Read original inputs and keep the linking information on the scorer's side."""
    import sys
    sys.path.insert(0, str(root))
    from frozen import study
    source, key = study()
    groups = defaultdict(dict)
    for r in key.values():
        if r["family"] in VARIANTS:
            groups[r["base_id"]][r["variant"]] = r

    triples, public, mapping = [], [], {}
    for base in sorted(groups):
        g = groups[base]
        first = g["matching_obligation"]
        kind, alternative = VARIANTS[first["family"]]
        records = (first, g["add_matching_prohibition"], g[alternative])
        if tuple(r["expected_status"] for r in records) != TARGET:
            raise ValueError("Unexpected reference sequence in the source archive")
        ids = []
        for r in records:
            cid = r["case_id"]
            item = source[cid]
            new = digest("review-id-v1", cid)[:24]
            ids.append(new)
            mapping[cid] = new
            # Explicit allowlist. No base, world, variant or target is exported.
            evidence = [{"id": e["id"], "text": e["text"]} for e in item["evidence"]]
            public.append({"id": new, "query": item["query"], "evidence": evidence})
        triples.append((kind, tuple(ids)))
    if len(set(mapping.values())) != 72 or len(triples) != 24:
        raise ValueError("Expected 24 triples of distinct cases")
    public.sort(key=lambda row: digest("review-order-v1", row["id"]))
    return public, triples, mapping


def write_rows(path, rows):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def unique_fields(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError(f"Repeated JSON field {k!r}")
        result[k] = v
    return result


def read_predictions(path, expected):
    predictions = {}
    with path.open(encoding="utf-8-sig") as f:
        for line_number, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line, object_pairs_hook=unique_fields)
            except ValueError as error:
                raise ValueError(f"Line {line_number}: {error}") from error
            if not isinstance(row, dict) or not isinstance(row.get("id"), str):
                raise ValueError(f"Line {line_number}: missing or invalid ID")
            key = row["id"]
            if key not in expected:
                raise ValueError(f"Line {line_number}: unknown ID {key!r}")
            if key in predictions:
                raise ValueError(f"Line {line_number}: duplicate ID {key!r}")
            raw = row.get("verdict")
            predictions[key] = raw.strip() if isinstance(raw, str) else ""
    missing = expected - predictions.keys()
    if missing:
        raise ValueError(f"Missing {len(missing)} IDs, including {min(missing)!r}")
    return predictions


def scores(triples, predictions):
    def counts(subset):
        seq = [tuple(predictions[k] for k in ids) for ids in subset]
        flat = [p for items in seq for p in items]
        return {
            "triples": len(seq),
            "duty_alone_supported": sum(a == TARGET[0] for a, b, c in seq),
            "matching_prohibition_conflict": sum(b == TARGET[1] for a, b, c in seq),
            "other_prohibition_supported": sum(c == TARGET[2] for a, b, c in seq),
            "support_preserved": sum(a == TARGET[0] and c == TARGET[2] for a, b, c in seq),
            "all_three_correct": sum(t == TARGET for t in seq),
            "views": len(flat),
            "correct_views": sum(p == q for t in seq for p, q in zip(t, TARGET)),
            "abstentions": flat.count("ABSTAIN"),
            "invalid_other": sum(p not in LABELS and p != "ABSTAIN" for p in flat),
        }
    return {kind: counts([ids for k, ids in triples if kind in ("all", k)])
            for kind in ("all", "roles", "action")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="extracted resource directory")
    parser.add_argument("command", choices=["export", "score"])
    parser.add_argument("file", type=Path, help="new input file for export, or predictions to score")
    args = parser.parse_args()
    try:
        public, triples, mapping = load(args.root)
        if args.command == "export":
            write_rows(args.file, public)
            print(f"Wrote {len(public)} inputs to {args.file}")
        else:
            verdicts = read_predictions(args.file, set(mapping.values()))
            print(json.dumps(scores(triples, verdicts), indent=2))
    except (OSError, BadZipFile, KeyError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
