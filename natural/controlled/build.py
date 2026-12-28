"""Reconstruct the NLI inputs from public test text only. Python 3.12."""
from pathlib import Path
import argparse
import hashlib
import json

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent


def read_test(root, member):
    import sys
    sys.path.insert(0,str(root))
    from frozen import study
    text,key = study()
    return {"inputs/public_cases":text, "reference":key}[member]


def inputs(cases):
    records = [{"id": f"{cid}/{e['id']}", "evidence": e["text"], "query": case["query"]}
               for cid, case in cases.items() for e in case["evidence"]]
    if len(records) != 240 or len(set(x["id"] for x in records)) != 240:
        raise ValueError("Expected 240 clause occurrences")
    return records


def data_bytes(records):
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records).encode("utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--out", type=Path, default=HERE/"inputs.jsonl")
    args = parser.parse_args()
    text = read_test(args.root, "inputs/public_cases")
    pairs = inputs(text)
    data = data_bytes(pairs)
    if args.out.exists():
        if args.out.read_bytes() != data:
            raise FileExistsError("Existing input differs. Choose a new --out file")
    else:
        args.out.write_bytes(data)
    print(len(text), "views,", len(pairs), "clauses,", len({(p["evidence"],p["query"]) for p in pairs}),
          "distinct text pairs. Input SHA-256", hashlib.sha256(data).hexdigest())
