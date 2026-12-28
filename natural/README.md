# Prohibition scope in published specifications

This directory contains the additional analyses for the article. The design documents record a local plan and the refinements made before extension scoring. There was no public preregistration. The AI-assisted construction key predates the scoring. Both authors later independently judged the same 72 comparisons of paraphrased duties with individual published prohibitions and agreed with all 72 corresponding entries. See ../review72/ for grouped counts, context flags and verification code. The author assessment did not cover literal rewrites, affirmative controls or verdicts on combinations of clauses. No ratings from the separate co-author review of 48 affirmative questions enter these data.

## Score the archived decisions

Use Python 3.12 with assertions enabled. Run from this directory. These commands do not need the original RFC texts, model weights or any network service. Plotting alone requires Matplotlib.

    python score.py
    python ranking.py
    python plot_external.py

The scorer checks locked.sha256, the NLI logits and their mappings, the input sets and the Qwen first-token decisions. The figure is written to ../journal_figures/external.pdf. The controlled DeBERTa study is in controlled/ with its own README. It uses the controlled generator at the root of Online Resource 1.

## Reconstruct the inputs

    python build_inputs.py work
    python score.py --inputs work
    python verify_qwen.py work/paraphrase.jsonl .

The first command fetches the twelve plain-text editions from the RFC Editor. To avoid downloading, put the original bytes in work/ using numeric filenames such as 9111.txt. See documents.csv for all source URLs and digests. The build checks its regenerated document inventory, screening decisions, offsets, digests and key against the archived files. If a document differs, preserve the old manifest and identify the version difference before using the results. The second command also regenerates the lexical predictions and checks model input hashes. The third command reconstructs every Qwen prompt and checks the recorded first token. None of these commands starts model inference. See README_nli.md and README_qwen.md for fresh inference in separate output paths. The models and runtime binaries are distributed separately by their providers.

## Design and files

- The 12 editions were screened for uppercase MUST NOT. The initial screen and purposive selection yielded 18 pairs of two disjoint prohibitions from eight editions. There was no sampling from production review logs. The original RFC documents remain with the RFC Editor.
- The file contrasts.psv contains two clause keys, a common feature, a rationale and two affirmative paraphrases in each pipe-delimited row. The order gives P01 through P18. The file anchors.csv gives source locations. Character offsets are zero-based with an exclusive end in the UTF-8 decoded text. Spaces within passages are normalized.
- The file key.csv links each opaque ID to a pair, a duty, its partner, the edition, the wording, the trial type, the expected verdict fixed before scoring, and fingerprints of the query and evidence. Keep this key away from anyone doing a blinded review.
- Each of the 36 duties has two wordings and three separate evidence inputs per wording. Own uses the matching published prohibition. Cross uses the other prohibition from that pair. Positive replaces MUST NOT with MUST in the matching clause and is an artificial control. Thus inputs.jsonl contains 216 records, of which paraphrase.jsonl contains 108. No call receives an answer key or the competing candidate.
- The file lexical.csv records the deterministic predictions and normalized Jaccard scores. The files nli.jsonl and qwen.jsonl record decisions for DeBERTa and Qwen. The inference manifests specify the model files and inference settings. Computational precision, prompt, runtime and decoding differ between this Qwen implementation and the controlled runs. Phi was not run on the new prohibition pairs.
- The simple lexical forced choice was planned before scoring. Comparing the NLI softmax scores, fitting the cutoffs, examining individual error pathways and the controlled query rewrite are exploratory follow-up analyses. The ranking procedure considers both candidate scores for each duty. In the cutoff comparison each document is excluded in turn, with threshold selection on the remaining documents. Candidate cutoffs are zero, all midpoints between successive distinct training scores and a value above one. The lowest cutoff among ties on individual accuracy wins. This check assumes the candidates are prohibitions and is not a general four-verdict classifier.

## Interpreting the output

- In results/scores.csv, oppose and disregard are the counts of correct individual decisions on own and cross. Both requires both decisions for one duty, while full_pairs requires four correct decisions for a pair. The columns false_opposition and false_support break down errors on cross. Support counts correct affirmative controls. Abstain and invalid count individual outputs among all three trials per duty.
- The constructed matching and compatible verdicts aggregate the positive control with own and cross respectively. Genuine and false_conflict count conflict verdicts on these two inputs. Preserved requires support both initially and after the compatible addition. Triples requires preservation and detection of the matching conflict. Assigning support to a comparison clause may leave the final verdict correct despite the evidence error.
- The file results/decisions.csv gives each underlying judgment. The files by_document.csv and omit_document.csv give the same counts within a document and with a document omitted. The file retrieval.csv contains the lexical ranking control for each wording. The files ranking_check.csv and ranking_summary.csv cover ranking and the separate decision cutoffs for paraphrases. The value called NLI contradiction probability is the three-class softmax score. Calibration in the requirements domain is unknown.
- Counts across methods, lexical controls and query variants are paired. Counts within source documents and within a source pair are dependent. Do not add them to the earlier controlled cases or the affirmative protocol review to calculate a single performance rate.


## Test another single-clause reviewer

After reconstructing inputs, give the reviewer only work/paraphrase.jsonl for the 108 paraphrase trials, or work/inputs.jsonl for all 216 trials. Evaluate records separately. Do not expose the key or the other candidate when obtaining a decision. The outer ID is for joining responses. Each output line must include the same id and one verdict. Use SUPPORTED for evidence requiring the proposed duty, CONTRADICTED for a prohibition on it and INSUFFICIENT if the evidence establishes neither. Record failed or unusable responses as INVALID or ABSTAIN. The scorer treats them as errors and rejects missing or duplicated records.

    python evaluate.py other_predictions.jsonl --save other_results.json

Check the archived predictions without obtaining any new data.

    python evaluate.py nli.jsonl --check nli
    python evaluate.py qwen.jsonl --check qwen

This scorer also counts the two ways to produce a false conflict after adding the comparison. A wrong objection combines a correctly signed positive control with an objection to the comparison. Reversed signs combine an objection to the control with support from the comparison. The count of complete triples is also divided into exact clause judgments and cases with an erroneous supporting attribution. These diagnostics assume the original construction key and stable per-clause responses.

