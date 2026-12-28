"""Post-hoc sensitivity analysis. Change only two query frames, preserving the evidence."""
import argparse
from pathlib import Path
import re
from build import HERE, ROOT, read_test, inputs, data_bytes

def rewrite(q):
    prefix = "Assess the proposed obligation: provided that "
    if q.startswith(prefix) and q.endswith("."):
        return "Provided that " + q[len(prefix):]
    m = re.fullmatch(r"Does (.+?) require (.+)\?",q)
    if m:
        return m[1]+" requires "+m[2]+"."
    raise ValueError(f"Unknown query template {q!r}")

def transform(rows):
    return [dict(r,query=rewrite(r["query"])) for r in rows]

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=ROOT)
    p.add_argument("--out",type=Path,default=HERE/"declarative_inputs.jsonl")
    args=p.parse_args()
    original=inputs(read_test(args.root,"inputs/public_cases"))
    modified=transform(original)
    data=data_bytes(modified)
    if args.out.exists():
        if args.out.read_bytes()!=data:
            raise FileExistsError("Existing file differs. Use a new --out file.")
    else:
        args.out.write_bytes(data)
    print(len(modified), "occurrences,",len({(x["query"],x["evidence"]) for x in modified}),"distinct rewritten pairs")
