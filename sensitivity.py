"""Reproduce the retrospective exclusions and the ranking/error cross-tabulation.

Run from the root of the extracted supplement:
    python sensitivity.py
    python sensitivity.py --inputs natural/work/paraphrase.jsonl

The second invocation additionally verifies the original text screen using
the 108 reconstructed paraphrase inputs from natural/build_inputs.py.
The analyses never re-fit a cutoff or change the primary reference key.
All ranks here are based on the DeBERTa contradiction softmax, even when
conditioning the Qwen counts. Only the published prohibitions enter scores.
"""

import argparse
import csv
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
import re

NAT = Path(__file__).resolve().parent / "natural"
# Standalone "any" in either original prohibition flags the entire source pair.
# These clause identifiers permit verification without redistributing the text.
ANY = set("""4918-26 7950-25 9112-02 4918-20 7950-29 7950-23
             9114-30 9112-11 4918-09 7950-20 4918-05 7950-21""".split())
C, I, S = "CONTRADICTED", "INSUFFICIENT", "SUPPORTED"


def check(value, message):
    if not value:
        raise ValueError(message)


def table(name):
    with (NAT / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def unique(rows, field="id"):
    result = {}
    for r in rows:
        check(r[field] not in result, "Duplicate " + field)
        result[r[field]] = r
    return result


def records(path):
    with path.open(encoding="utf-8") as f:
        return unique(json.loads(line) for line in f if line.strip())


def trials(inputs):
    refs = unique(r for r in table("key.csv") if r["wording"] == "paraphrase")
    anchors = unique(table("anchors.csv"), "key")
    check(len(refs) == 108 and len(anchors) == 36, "Incorrect study size")
    check(ANY <= anchors.keys(), "Unknown screened clause")
    groups = defaultdict(dict)
    for i, r in refs.items():
        a, b, k = r["anchor"], r["partner"], r["kind"]
        check(k not in groups[a], "Repeated trial type")
        check(r["expected"] == {"own": C, "cross": I, "positive": S}[k], "Wrong label")
        check(r["pair"] == anchors[a]["pair"] == anchors[b]["pair"] and
              r["rfc"] == anchors[a]["rfc"] == anchors[b]["rfc"] and a != b,
              "Source pairing mismatch")
        if k != "positive":
            source = b if k == "cross" else a
            check(anchors[source]["sha256"] == r["evidence_sha256"], "Clause mismatch")
        groups[a][k] = i
    check(groups.keys() == anchors.keys(), "Missing trial")
    for group in groups.values():
        check(set(group) == {"own", "cross", "positive"} and
              len({refs[i]["query_sha256"] for i in group.values()}) == 1, "Broken duty")
    check(set(Counter(r["pair"] for r in anchors.values()).values()) == {2},
          "Expected two source clauses per pair")
    if inputs:
        text = records(inputs)
        check(text.keys() == refs.keys(), "Reconstructed trial IDs differ")
        for i, r in refs.items():
            for field in ("evidence", "query"):
                check(sha256(text[i][field].encode()).hexdigest() == r[field + "_sha256"],
                      "Input text changed")
        flagged = {a for a, g in groups.items()
                   if re.search(r"\bany\b", text[g["own"]]["evidence"], re.I)}
        check(flagged == ANY, "Original quantifier screen changed")
        print("All 108 paraphrase inputs and the 12 flagged clauses verified.")
    return groups, anchors


def score(inputs):
    groups, anchors = trials(inputs)
    flagged = {anchors[a]["pair"] for a in ANY}
    check(flagged == set("P03 P04 P07 P08 P09 P10 P12 P13 P14".split()), "Screen mismatch")
    nli = records(NAT / "nli.jsonl")
    qwen = records(NAT / "qwen.jsonl")
    rank_table = unique((r for r in table("results/ranking_check.csv")
                         if r["metric"] == "NLI contradiction probability"), "anchor")
    check(rank_table.keys() == groups.keys() and len(nli) == 216 and
          qwen.keys() == {i for g in groups.values() for i in g.values()}, "Coverage mismatch")
    label = {"contradiction": C, "entailment": S, "neutral": I}
    qlabel = {50: S, 3067: C, 2801: I}
    probabilities = {}
    for i in qwen:
        logits = nli[i]["logits"]
        check(set(logits) == set(label) and all(map(math.isfinite, logits.values())),
              "Unexpected NLI logits")
        check(label[max(label, key=logits.get)] == nli[i]["verdict"], "NLI label mismatch")
        check(qwen[i]["valid"] and len(qwen[i]["token_ids"]) == 1 and
              qlabel[qwen[i]["token_ids"][0]] == qwen[i]["verdict"], "Qwen token mismatch")
        top = max(logits.values())
        probabilities[i] = math.exp(logits["contradiction"] - top) / sum(
            math.exp(v - top) for v in logits.values())
    ranks = {}
    for a, g in groups.items():
        ranks[a] = probabilities[g["own"]] > probabilities[g["cross"]]
        check(ranks[a] == int(rank_table[a]["rank"]), "Archived ranking mismatch")
    # Documents, duties, correct NLI ranks, then for each model the number
    # of matched objections, correctly ignored comparisons, joint successes,
    # false objections, joint failures on ranked duties and false objections
    # on ranked duties. No independent rank is measured for Qwen.
    expected = {
        "full": (8, 36, 35, (33,17,16,16,19,15), (36,13,13,23,22,22)),
        "omit_XMPP": (7, 30, 29, (27,17,16,10,13,9), (30,13,13,17,16,16)),
        "omit_any": (5, 18, 18, (18,8,8,10,10,10), (18,8,8,10,10,10)),
        "omit_both": (4, 12, 12, (12,8,8,4,4,4), (12,8,8,4,4,4)),
    }
    print("subset,model,documents,duties,NLI_rank_correct,match,ignore,both,"
          "false_objections,joint_fail_given_rank,false_objections_given_rank")
    for name, ref in expected.items():
        keys = [a for a, r in anchors.items()
                if not (name in ("omit_XMPP", "omit_both") and r["rfc"] == "6121")
                and not (name in ("omit_any", "omit_both") and r["pair"] in flagged)]
        size = (len({anchors[a]["rfc"] for a in keys}), len(keys), sum(ranks[a] for a in keys))
        check(size == ref[:3], "Unexpected subset size or rank")
        for model, archive, target in zip(("DeBERTa","Qwen"), (nli,qwen), ref[3:]):
            rates = []
            errors = Counter()
            for a in keys:
                own, cross = (archive[groups[a][k]]["verdict"] for k in ("own", "cross"))
                joint = own == C and cross == I
                rates.append((own == C, cross == I, joint, cross == C,
                              ranks[a] and not joint, ranks[a] and cross == C))
                if ranks[a] and not joint:
                    errors[own, cross] += 1
            counts = tuple(map(sum, zip(*rates)))
            check(counts == target, f"Changed result for {name}, {model}")
            print(name, model, *size, *counts, sep=",")
            if model == "DeBERTa" and name == "full":
                check(errors == {(C,C):15, (S,S):2, (S,I):1, (C,S):1},
                      "Unexpected breakdown of the 19 joint failures")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, help="Reconstructed paraphrase.jsonl")
    score(parser.parse_args().inputs)
