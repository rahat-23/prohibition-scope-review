# Controlled DeBERTa NLI comparison

This folder contains two additional clause-level runs of the same pretrained NLI model used for the specification extension. They use the 192 controlled views from the original evaluation. The first run passes the original query text and a single evidence clause to the classifier. After observing different scores on the two query templates, we ran a sensitivity check using declarative hypotheses. The conversions change only the framing of the query.

- A query in the form “Does X require Y?” becomes “X requires Y.”
- A query starting with “Assess the proposed obligation: provided that ” begins with “Provided that ” in the sensitivity run. The rest of the text stays the same.

Each run uses 240 occurrences comprising 180 distinct evidence-query text pairs. The model sees only the evidence as premise followed by the query as hypothesis. Case and clause IDs serve only to match predictions to inputs. The NLI classifier receives neither a domain-specific scope instruction nor additional examples. The cross-encoder predicts contradiction, entailment or neutral. Their operational mappings are oppose, support and irrelevant. The same aggregation rule as the Qwen and Phi clause-level protocols gives a conflict when both signs are present and insufficient evidence when both are absent. Each run includes 12 automatic insufficient verdicts on empty inputs. The comparison measures a specific use of this NLI classifier. The generic NLI relations are imperfect proxies for obligation semantics.

## Verify the two runs

Use Python 3.12 in this directory. No network or additional packages are needed to reconstruct and score archived predictions. Keep the frozen/ directory containing the synthetic generator at the root of the package. Run analyze.py and verify_additions.py from that root first if the stored original outputs have been removed.

    python build.py
    python declarative.py
    python score.py
    python score.py --declarative
    python compare.py
    python check_aggregation.py

The first two commands reconstruct the matched inputs from the public evaluation cases. The scoring commands reconstruct them directly from the same source, check their digests against the inference manifests, verify the saved logits and decisions, and use the construction labels only for evaluation. Both runs preserve the original case order and clause texts. The final check reaggregates the earlier constrained FP32 predictions for Qwen and Phi through this scorer and compares their individual verdicts, triples, representation partitions and replay summaries with the original analysis.

## Inspect results

The files predictions.jsonl and declarative_predictions.jsonl store raw logits and their corresponding labels. Their manifests record revision, execution settings and checksums. The two output directories results/ and results_declarative/ use the same field definitions. The template column always identifies the original query frame.

- methods.csv, perclass.csv and cases.csv provide the complete view scores. Macro-F1 in methods.csv is a percentage. Per-class F1 is a fraction. A complete scenario requires four correct verdicts.
- clause_summary.csv distinguishes original occurrences from distinct text pairs. The full breakdown appears in clause_calls.csv.
- addition_summary.csv and addition_views.csv describe the 24 three-view tests. The preservation column requires support on the original duty and the compatible addition. The complete column also requires conflict on the matching prohibition.
- replay.csv and replay_views.csv recompute decisions using reference-based correction of inapplicable prohibitions and a control removing all prohibitions. A targeted clause already predicted irrelevant requires no relabeling.
- paired_frames.csv compares the same cases before and after rewriting. compatible_clauses.csv records how each of the two clause decisions affects a compatible addition.

## Repeat inference

Use the environment described in ../README_nli.md, reconstruct the inputs as above, and select unused output paths. The first command can retrieve the pinned public weights. The second uses the same cached files.

    python ../infer_nli.py inputs.jsonl repeat_raw.jsonl --model-dir model --fetch
    python ../infer_nli.py declarative_inputs.jsonl repeat_declarative.jsonl --model-dir model
    python score.py --pred repeat_raw.jsonl --out repeat_raw
    python score.py --declarative --pred repeat_declarative.jsonl --out repeat_declarative

Compare predictions by ID. Logits can differ slightly by implementation. Neither the alternate phrasing nor any replay adds independent data. Query frames occur on different scenarios, so differences between the original template subsets alone do not isolate the effect of wording. The paired rewrite tests a specific conversion on the same cases.
