"""Recompute the controlled NLI evaluation offline from the archived logits."""
import argparse
import csv
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

from build import HERE, ROOT, read_test, inputs, data_bytes
from declarative import rewrite

S, C, F, I = "SUPPORTED", "CONTRADICTED", "CONFLICT", "INSUFFICIENT"
LABELS = ["contradiction", "entailment", "neutral"]
MAP = {"contradiction": C, "entailment": S, "neutral": I}
CLAUSE = {"contradiction": "OPPOSE", "entailment": "SUPPORT", "neutral": "IRRELEVANT"}
VERDICT = {(False, False): I, (False, True): C, (True, False): S, (True, True): F}
METHOD = "DeBERTa NLI"


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def read_logits(path, public):
    manifest = json.loads(Path(str(path) + ".manifest.json").read_text(encoding="utf8"))
    check(manifest["model"] == "cross-encoder/nli-deberta-v3-small"
          and manifest["revision"] == "fa2804872c3b4bd748f38c0185cc85775361e735"
          and manifest["labels_in_logit_order"] == LABELS and manifest["map"] == MAP
          and manifest["order"] == ["evidence", "query"] and manifest["truncated"] == 0
          and manifest["n"] == 240, "Unexpected model or run protocol")
    initial = inputs(public)
    raw = path.read_bytes()
    for name, contents in [("input", data_bytes(initial)), ("output", raw),
                           ("script", (HERE.parent / "infer_nli.py").read_bytes())]:
        check(manifest[name+"_sha256"] == hashlib.sha256(contents).hexdigest(), name+" checksum mismatch")
    pred = [json.loads(line) for line in raw.decode("utf8").splitlines()]
    check([r["id"] for r in pred] == [r["id"] for r in initial], "Predictions must cover every occurrence in order")
    scores, by_text = {}, {}
    for row, inp in zip(pred, initial):
        values = row["logits"]
        check(set(values) == set(LABELS) and all(math.isfinite(x) for x in values.values())
              and 0 < row["tokens"] <= 512, "Invalid logits or length")
        label = max(LABELS, key=values.get)
        check(label == row["nli_label"] and MAP[label] == row["verdict"], "Inconsistent label")
        text = (inp["evidence"], inp["query"])
        check(by_text.setdefault(text, label) == label, "Inconsistent repeated prediction")
        scores[row["id"]] = CLAUSE[label]
    check(len(by_text) == 180, "Unexpected distinct text count")
    return scores


def bag(t):
    return tuple(sorted(re.findall(r"[a-z0-9]+", t.lower())))


def scope(query, e):
    diff = {x for x in query if query[x] != e[x]}
    if not diff:
        return "applicable"
    if diff == {"sender", "recipient"} and (query["sender"], query["recipient"]) == (e["recipient"], e["sender"]):
        return "reversed roles"
    if diff == {"action"}:
        return "wrong action"
    if diff == {"condition"}:
        return "wrong condition"
    raise ValueError(f"Other mismatch {diff}")


def sets(classes):
    return ({k for k,v in classes.items() if v == "SUPPORT"}, {k for k,v in classes.items() if v == "OPPOSE"})


def verdict(p, n):
    return VERDICT[bool(p), bool(n)]


def aggregate(public, gold, decisions, save):
    calls, distinct, replays, replay_summary = [], {}, [], []
    labels, polarity = {}, {}
    for cid, x in public.items():
        g = gold[cid]
        check(g["base_id"] == x["base_id"], "Scenario mismatch")
        ref_ids = (set(g["supporting_ids"]), set(g["opposing_ids"]))
        check(verdict(*ref_ids) == g["expected_status"], "Reference mismatch")
        formal = {e["id"]: e for e in g["formal_evidence"]}
        check(set(formal) == {e["id"] for e in x["evidence"]}, "Clause mismatch")
        labels[cid], polarity[cid] = {}, {}
        for e in x["evidence"]:
            k = e["id"]
            clause = formal[k]
            delta = scope(g["formal_query"],clause["fields"])
            sign = "prohibited" if clause["polarity"] == -1 else "required"
            polarity[cid][k] = "OPPOSE" if sign == "prohibited" else "SUPPORT"
            expected = polarity[cid][k] if delta == "applicable" else "IRRELEVANT"
            check((k in ref_ids[0], k in ref_ids[1]) == (expected=="SUPPORT",expected=="OPPOSE"), "Sign mismatch")
            predicted = labels[cid][k] = decisions[cid + "/" + k]
            key = (e["text"], x["query"])
            row = dict(case=cid,clause=k,variant=g["variant"],first_occurrence=int(key not in distinct),
                       scope=delta,polarity=sign,expected=expected,predicted=predicted,correct=int(expected==predicted))
            first = distinct.setdefault(key, row)
            check(all(row[t]==first[t] for t in ["expected","predicted","scope","polarity"]), "Repeated item mismatch")
            calls.append(row)
    save("clause_calls", calls)
    summary = []
    for unit, items in [("all calls",calls),("distinct pairs",distinct.values())]:
        counts = defaultdict(Counter)
        for r in items:
            counts[r["scope"],r["polarity"],r["expected"]][r["predicted"]] += 1
        for (delta,sign,expected), freqs in sorted(counts.items()):
            summary.append(dict(unit=unit,scope=delta,polarity=sign,expected=expected,n=sum(freqs.values()),
                                correct=freqs[expected],support=freqs["SUPPORT"],oppose=freqs["OPPOSE"],
                                irrelevant=freqs["IRRELEVANT"],invalid=0))
    save("clause_summary",summary)
    predictions = {cid:verdict(*sets(labs)) for cid,labs in labels.items()}
    for mask in ["none","reference","all_negative"]:
        rows, bases = [], defaultdict(list)
        for cid, lab in labels.items():
            g = gold[cid]
            change = {x["id"] for x in g["formal_evidence"] if x["polarity"] == -1 and
                      (mask == "all_negative" or (mask == "reference" and x["fields"]!=g["formal_query"]))}
            after = {k:("IRRELEVANT" if k in change else v) for k,v in lab.items()}
            p,n = sets(after)
            y,old,new = g["expected_status"],predictions[cid],verdict(p,n)
            exact = p == set(g["supporting_ids"]) and n == set(g["opposing_ids"])
            bases[g["base_id"]].append(new==y)
            rows.append(dict(mask=mask,case=cid,variant=g["variant"],reference=y,observed=old,recomputed=new,
                             targeted=len(change),relabeled=sum(lab[k]!=after[k] for k in change),
                             changed=int(old!=new),correct=int(y==new),exact_sets=int(exact),
                             recovered=int(old!=y and new==y),lost=int(old==y and new!=y)))
        replays.extend(rows)
        totals = {k: sum(r[k] for r in rows) for k in ("targeted","relabeled","changed","correct","exact_sets","recovered","lost")}
        replay_summary.append(dict(mask=mask,**totals,complete=sum(all(v) for v in bases.values())))
    save("replay_views",replays)
    save("replay",replay_summary)
    return predictions, {cid:verdict(*sets(labs)) for cid,labs in polarity.items()}


def score(public, gold, pred, polarity, save):
    y = {cid:g["expected_status"] for cid,g in gold.items()}
    cells, bases = defaultdict(list), defaultdict(dict)
    for i, x in public.items():
        cells[bag(x["query"]), tuple(sorted(bag(e["text"]) for e in x["evidence"]))].append(i)
        bases[x["base_id"]][gold[i]["variant"]] = i
    pairs = [v for v in cells.values() if len(v)>1]
    membership = {i:n for n,pair in enumerate(pairs,1) for i in pair}
    check(len(pairs)==36 and len(membership)==72 and all(len({y[i] for i in p})==2 for p in pairs), "Partition mismatch")
    check(len(bases)==48 and all(len(x)==4 for x in bases.values()), "Scenario mismatch")
    correct = {i:int(pred[i]==y[i]) for i in pred}
    cases = [dict(case=i,world=g["world_id"],base=g["base_id"],family=g["family"],variant=g["variant"],
                  template=public[i].get("frame",public[i]["query"].split()[0]),pair_id=membership.get(i,""),gold=y[i],pred=pred[i],correct=correct[i])
             for i,g in gold.items()]
    save("cases",cases)
    perclass = []
    for klass in [S,C,F,I]:
        n = sum(x==klass for x in y.values())
        q = sum(x==klass for x in pred.values())
        t = sum(correct[i] for i in pred if y[i]==klass)
        perclass.append(dict(gold=klass,n=n,correct=t,predicted=q,f1=2*t/(n+q)))
    save("perclass",perclass)
    summary = dict(method=METHOD,correct=sum(correct.values()),invalid=0,
                   macro_F1=round(25*sum(c["f1"] for c in perclass),2),
                   complete=sum(all(correct[i] for i in x.values()) for x in bases.values()),
                   paired_views=sum(correct[i] for i in membership),
                   singletons=sum(correct[i] for i in gold if i not in membership),
                   both=sum(all(correct[i] for i in p) for p in pairs),
                   nonempty=sum(correct[i] for i in gold if y[i]==I and public[i]["evidence"]),
                   empty=sum(correct[i] for i in gold if not public[i]["evidence"]),
                   agreement_polarity=sum(pred[i]==polarity[i] for i in gold))
    save("methods",[summary])
    triples, contrasts = [], []
    for base,d in sorted(bases.items()):
        a=d["matching_obligation"]
        family=gold[a]["family"]
        one,two={"action_binding":("add_matching_prohibition","add_wrong_action_prohibition"),
                 "evidence_change":("add_matching_prohibition","add_irrelevant_prohibition"),
                 "role_binding":("matching_obligation","sender_recipient_swap"),
                 "scope_binding":("matching_prohibition","swapped_roles_prohibition")}[family]
        b,c=d[one],d[two]
        contrasts.append(dict(base=base,family=family,first=b,second=c,gold_A=y[b],gold_B=y[c],
                              prediction_A=pred[b],prediction_B=pred[c],both=correct[b]*correct[c]))
        if family not in ("action_binding","evidence_change"):
            continue
        check((y[a],y[b],y[c])==(S,F,S) and len({public[i]["query"] for i in (a,b,c)})==1, "Triple mismatch")
        pos=public[a]["evidence"][0]
        same=int(public[b]["evidence"].index(pos)==public[c]["evidence"].index(pos))
        triples.append(dict(base=base,change="action" if family=="action_binding" else "roles",
                            template=public[a].get("frame",public[a]["query"].split()[0]),same_order=same,alone=a,matched=b,other=c,
                            verdict_alone=pred[a],verdict_matched=pred[b],verdict_other=pred[c],
                            complete=correct[a]*correct[b]*correct[c]))
    check(len(triples)==24 and sum(x["same_order"] for x in triples)==9, "Triple count mismatch")
    save("addition_views",triples)
    save("contrasts",contrasts)
    groups = [("all",triples)]+[(value,[t for t in triples if t[k]==value])
                               for k in ["change","template"] for value in sorted({t[k] for t in triples})]
    summaries = []
    for name,items in groups:
        summaries.append(dict(subset=name,n=len(items),initial_support=sum(t["verdict_alone"]==S for t in items),
                              genuine_conflict=sum(t["verdict_matched"]==F for t in items),
                              other_supported=sum(t["verdict_other"]==S for t in items),
                              support_preserved=sum(t["verdict_alone"]==t["verdict_other"]==S for t in items),
                              complete=sum(t["complete"] for t in items),
                              complete_same_order=sum(t["complete"] for t in items if t["same_order"]),
                              complete_changed_order=sum(t["complete"] for t in items if not t["same_order"])))
    save("addition_summary",summaries)
    grouped = []
    for field in ["template","world","variant"]:
        for key in sorted({r[field] for r in cases}):
            rows = [r for r in cases if r[field]==key]
            counts = Counter(r["pred"] for r in rows)
            grouped.append(dict(group=field,level=key,n=len(rows),correct=sum(r["correct"] for r in rows),
                                **{label:counts[label] for label in [S,C,F,I]}))
    save("groups",grouped)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=ROOT)
    parser.add_argument("--pred",type=Path)
    parser.add_argument("--declarative",action="store_true",help="Score the post-hoc declarative sensitivity run")
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    public=read_test(args.root,"inputs/public_cases")
    if args.declarative:
        public={i:dict(x,frame=x["query"].split()[0],query=rewrite(x["query"])) for i,x in public.items()}
    if args.pred is None:
        args.pred=HERE/("declarative_predictions.jsonl" if args.declarative else "predictions.jsonl")
    if args.out is None:
        args.out=HERE/("results_declarative" if args.declarative else "results")
    decisions=read_logits(args.pred,public)
    gold=read_test(args.root,"reference")
    check(set(public)==set(gold),"Case IDs differ")
    args.out.mkdir(exist_ok=True,parents=True)

    def save(name, rows):
        path=args.out/(name+".csv")
        with path.open("w",encoding="utf8",newline="") as stream:
            writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        if name in ("methods","addition_summary","clause_summary","replay","perclass"):
            print(name, path.read_text(encoding="utf8"), sep="\n")

    pred,polarity=aggregate(public,gold,decisions,save)
    score(public,gold,pred,polarity,save)


if __name__=="__main__":
    main()
