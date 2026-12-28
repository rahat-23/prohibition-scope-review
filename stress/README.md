# Conditional prohibitions

This directory is a fully controlled follow-up. It uses no human labels. The four binary states of two components are independent and exhaustive within each fictional system. For example, the artificial queue has only empty and full states. The design stipulates these states even where an actual implementation might allow others. Each transfer is required in a single state. A prohibition with a one-component condition covers exactly two states. In the state under review its reference label follows by direct membership. All four combinations of applicability occur within each duty.

## Check the archived run offline

From this directory, use Python 3.12 with the standard library.

    python -B check.py
    python -B control.py

The design digest file records the generator, plan, key, inputs and inference script. These hashes are an integrity check, not an external timestamp. The code and this extension were prepared with AI assistance. No claim of preregistration or independent annotation is made. The control based on token inclusion was added after running the classifier.

## Rebuild or rerun

Run the commands in a working copy of the supplement, starting from stress/. Use new output directories. The inference dependencies and pinned model files are described in ../natural/README_nli.md. The authors' run used a local CPU and the additional network restrictions in offline_cpu.py. The runner is ../natural/infer_nli.py. It sends no model inputs to a hosted provider.

    python -B generate.py ../fresh_state_inputs
    cd ../fresh_state_inputs
    python -B ../stress/offline_cpu.py /absolute/path/to/local/model

The last command uses Linux and libseccomp.so.2 to disable network sockets before loading inference dependencies. It fails closed when unsupported. The three pinned files must be present locally. Compare the generated records by id and argmax with stress/nli.jsonl. Numerical logits can depend on platform. The archived manifest refers to the shared inference script. The first, incomplete process supplied no observations. The full run used offline execution. No model weights or local installation paths are distributed.

## Counts and column definitions

Twelve transfer vocabularies times four component states give 48 distinct duties. Reversing the two conjuncts gives 96 query renderings. For each, two candidate prohibitions can each match or mismatch the proposed state. A and B denote the same components in all presentations. Each of the four candidate pairs is scored with A then B and B then A in the premise. One sentence at a time there are only four different candidates per query rendering. Single calls are cached by text. Thus 768 paired and 384 single calls are distinct, while the key has 384 records, one per query rendering and candidate pair.

The gold column in key.csv has the A and B bits in that order. Preserve leading zeroes. In scores.csv, isolated gives the single-clause labels in A and B order and joint gives the two concatenated-premise labels in AB and BA order. The label 1 means contradiction, 0 means neutral, and E means entailment. No affirmative evidence is supplied. Each paired premise is scored against contradiction if either prohibition covers the proposed state, and neutral otherwise. The exact objection set contains only individual contradiction predictions. exact_relations also rejects erroneous entailment. The any test on isolated decisions asks whether at least one clause elicited a contradiction. It is a binary diagnostic, separate from the four-way aggregation rule.

Summary rows 00, 10, 01 and 11 partition the data. The same and different rows form an alternative partition based on the state words in the query. The column changed_context is one for different state words. The flip column counts label disagreements between premise orders. Totals for exact sets use the 384 key rows. Per-duty blocks require every relevant presentation to be correct. The token bounds maximize the number correct within equivalence classes having the same query bag and the same two ordered candidate bags. For the binary bound one candidate ordering is counted per key row. Swapping the order adds the same bound again.

The token control removes the word not from an individual prohibition and checks if all remaining lowercase alphanumeric tokens occur in the query. It predicts opposition for each such clause. In the mixed-state conditions the two state words both occur, so the rule cannot bind them to their components. It receives no hidden guard or class labels. Its success is a consequence of this template.

Run python -B parse_check.py to recover the labels from the rendered texts without consulting key.csv and to check both order comparisons. In the retrospective query-order check the premise is fixed. The prespecified premise-order comparison keeps the query fixed.
