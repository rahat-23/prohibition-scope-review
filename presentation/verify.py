"""Recompute the four prompt presentations from direct Qwen token records, offline."""
import argparse
import csv
import io
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "transfer"
sys.path.insert(0, str(BASE))
import direct
import direct_inputs
import descending

S, D, I, C = "SUPPORTED", "CONTRADICTED", "INSUFFICIENT", "CONFLICT"
TARGET = (S, C, S)
# First character: assignment of letters. Second: displayed sequence of verdicts.
CELLS = ("FF", "FR", "RF", "RR")
CODE = {"F":"forward", "R":"reverse"}

def check(condition, why):
    if not condition:
        raise ValueError(why)

def read_table(path, sep=","):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=sep))

def table(rows):
    stream = io.StringIO(newline="")
    w = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return stream.getvalue().encode()

def load(cell, keys, base, rebuilt):
    assignment, order = cell
    code = CODE[assignment]
    off_diagonal = assignment != order
    module = descending if off_diagonal else direct
    directory = (base if off_diagonal else BASE) / code
    meta = json.loads((directory/"manifest.json").read_text(encoding="utf8"))
    ref = json.loads((BASE/code/"manifest.json").read_text(encoding="utf8"))
    for field in ("model","revision","sha256","quantization","input_sha256","canonical_inputs_sha256",
                  "flags","template","arm","decision","evidence_id","settings","head_ids","labels",
                  "verdict","llama_server_sha256","build"):
        check(meta[field] == ref[field], cell+" manifest changed: "+field)
    check(module.sha(Path(module.__file__)) == meta["script_sha256"], cell+" runner digest")
    check(meta["sha256"] == direct.SHARDS and meta["revision"] == direct.REVISION, "model digest")
    check(meta["settings"]["n_predict"]==1 and meta["settings"]["temperature"]==0, "decoding")
    check(meta["arm"]=="direct" and meta["input_count"]==72, "wrong task")
    letters = "ABCD" if assignment=="F" else "DCBA"
    mapping = dict(zip(letters,(S,D,I,C)))
    token = {ord(k)-33:k for k in letters}
    check(meta["labels"]=={v:[k] for k,v in token.items()}, "label token IDs")
    check(meta["head_ids"]=={str(k):v for k,v in token.items()}, "head IDs")
    check(mapping==meta["verdict"], "code map")
    protocol = meta["protocol"]
    original = direct.protocol("forward")
    prefix = original["system"].rsplit("\n",4)[0]
    legend = [k+" = "+mapping[k] for k in letters]
    if order=="R":
        legend.reverse()
    check(protocol["system"]=="\n".join([prefix]+legend), cell+" incorrect option legend")
    check(protocol["itemwise"]==original["itemwise"], "instruction mismatch")
    check(module.protocol(code)==protocol and module.TEMPLATE==meta["template"], "protocol changed")
    data = [json.loads(line) for line in (directory/"calls.jsonl").read_text(encoding="utf8").splitlines()]
    check(len(data)==72 and {r["id"] for r in data}==set(keys), "duplicate or incomplete trials")
    if rebuilt:
        cases, path = rebuilt
        check(direct.sha(path)==meta["input_sha256"], "reconstructed inputs changed")
        check(direct.digest(direct.canonical(cases))==meta["canonical_inputs_sha256"], "canonical inputs")
        for case,r in zip(sorted(cases,key=lambda x:(x["evidence"],x["query"],x["id"])),data,strict=True):
            check(case["id"]==r["id"], "input order")
            msg = direct.messages(case, protocol)
            prompt = direct.TEMPLATE.format(system=msg[0]["content"],user=msg[1]["content"])
            check(direct.digest(direct.canonical(msg))==r["messages_sha256"], "message digest")
            check(direct.digest(prompt)==r["prompt_sha256"], "prompt digest")
    result = {}
    for r in data:
        check(r["valid"] and len(r["token_ids"])==1 and 0<r["input_tokens"]<4096, "invalid output")
        letter=token[r["token_ids"][0]]
        verdict=mapping[letter]
        check(r["raw_output"]==r["prediction"]==letter and r["verdict"]==verdict, "token mismatch")
        key=keys[r["id"]]
        u = (key["pair"],key["side"])
        result.setdefault(u,{})[int(key["view"])]=verdict
    check(len(result)==24 and all(set(x)=={0,1,2} for x in result.values()),"triples")
    return {u:tuple(x[j] for j in range(3)) for u,x in result.items()}, data

def run(base, inputs):
    raw = read_table(BASE/"direct_key.csv")
    keys={r["id"]:r for r in raw}
    check(len(raw)==len(keys)==72, "key length")
    sources={r["pair"]:r["rfc"] for r in read_table(BASE/"duties.psv","|")}
    check(len(sources)==12 and len(set(sources.values()))==8, "source coverage")
    rebuilt=None
    if inputs is not None:
        cases, derived = direct_inputs.build(inputs/"clause.jsonl")
        check([{k:str(v) for k,v in r.items()} for r in derived]==raw, "input key changed")
        path = inputs/"direct.jsonl"
        check(direct.prepare(path)==cases, "input reconstruction")
        rebuilt=(cases,path)
    results, details, summary, comparisons = {}, [], [], []
    token_counts=None
    for cell in CELLS:
        result, records=load(cell,keys,base,rebuilt)
        counts=[(r["id"],r["input_tokens"]) for r in records]
        if token_counts is not None:
            check(counts==token_counts, "inputs differ in order or token count")
        token_counts=counts
        results[cell]=result
        for (pair,side),(a,b,c) in sorted(result.items()):
            details.append(dict(cell=cell,pair=pair,side=side,rfc=sources[pair],alone=a,aligned=b,
                                compatible=c,complete=int((a,b,c)==TARGET)))
        summary.append(dict(cell=cell,assignment=CODE[cell[0]],verdict_order=CODE[cell[1]],
                            letter_order="ABCD" if cell[0]==cell[1] else "DCBA",
                            duties=len(result),alone_correct=sum(v[0]==S for v in result.values()),
                            conflicts_detected=sum(v[1]==C for v in result.values()),
                            compatible_correct=sum(v[2]==S for v in result.values()),
                            false_alerts=sum(v[2]==C for v in result.values()),
                            complete=sum(v==TARGET for v in result.values()),
                            pairs_complete=sum(all(result[p,s]==TARGET for s in "ab") for p in sources)))
    for factor, x, y in [("verdict_order","FF","FR"),("verdict_order","RF","RR"),
                         ("assignment","FF","RF"),("assignment","FR","RR"),
                         ("both","FF","RR"),("both","FR","RF")]:
        paired = [(results[x][u],results[y][u]) for u in results[x]]
        diffs = [sum(a[j]!=b[j] for a,b in paired) for j in range(3)]
        comparisons.append(dict(changed_factor=factor,first=x,second=y,changed_views=sum(diffs),
                alone_changed=diffs[0],aligned_changed=diffs[1],compatible_changed=diffs[2],
                changed_duties=sum(a!=b for a,b in paired),
                both_complete=sum(a==b==TARGET for a,b in paired),
                lost_complete=sum(a==TARGET and b!=TARGET for a,b in paired),
                gained_complete=sum(a!=TARGET and b==TARGET for a,b in paired),
                neither_complete=sum(a!=TARGET and b!=TARGET for a,b in paired)))
    return {"summary.csv":table(summary),"duties.csv":table(details),"comparisons.csv":table(comparisons)}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inputs",type=Path,help="Optional reconstructed clause.jsonl and direct.jsonl directory")
    p.add_argument("--runs",type=Path,default=HERE,help="New forward and reverse subfolders for descending letters")
    p.add_argument("--export",type=Path,help="Write recomputed tables to a fresh directory")
    a=p.parse_args()
    files=run(a.runs,a.inputs)
    if a.export:
        a.export.mkdir(parents=True,exist_ok=False)
        for name,content in files.items():
            (a.export/name).write_bytes(content)
    print(files["summary.csv"].decode(),files["comparisons.csv"].decode(),sep="")
    for name,content in files.items():
        check((HERE/name).read_bytes()==content,"different results in "+name)
    print("Verified 288 direct verdicts on 72 shared inputs across four presentations.")

