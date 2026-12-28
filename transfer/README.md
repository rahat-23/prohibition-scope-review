# Transfer to affirmative source requirements

## Scope and provenance

This exploratory follow-up asks whether a classifier can preserve support when the **affirmative** requirement is the published text. There are 24 originally affirmative sentences from 12 disjoint pairs in eight RFC editions. Each source supplies one affirmative duty. Both prohibitions in a test are counterfactual. They were formed by inserting NOT after MUST in the source and its partner respectively. Each duty was paraphrased for the query. These inputs do not establish that the specifications contain inconsistencies.

The follow-up was developed after the earlier experiments. There was no public preregistration. The 12 pairs and paraphrases were chosen before the additional inference and were reconstructed from the same recorded selections after a workspace interruption. Selection, paraphrasing, labeling, execution and analysis were AI-assisted. No new human assessment was performed. The earlier author judgments concerned different items. The interrupted Qwen attempt supplied no observations. All three Qwen conditions were run again from the beginning using the recorded design. This directory reports the complete DeBERTa and Qwen experiments and the deterministic construction control.

## Sampling and construction

The companion natural/documents.csv supplies source URLs and digests. The candidate screen in build.py normalizes prose, joins continuations and filters short segments with an uppercase affirmative MUST and selected sentence openings. The fields a and b in duties.psv are zero-based indices into that deterministic per-document list, not section numbers. This screen is a retrieval aid and has limited coverage. The 12 pairs were chosen purposively for contrast within a shared topic. They include closely related field names and broader changes in operation. All 24 selected sentences have one uppercase MUST. The start field of key.csv gives the affirmative source offset in the whitespace-normalized text after page-boundary repair. The source, query, evidence and modal-normalized fields give SHA-256 digests over UTF-8 text. The IDs sent to the model runner are opaque and do not enter the tokenizer.

| Pair | RFC | Sections for a and b |
|---|---|---|
| T01 | 5389 | 10.2.3, 10.2.3 |
| T02 | 5389 | 15.1, 15.1 |
| T03 | 5389 | 6, 6 |
| T04 | 9114 | 7.2.5, 7.2.7 |
| T05 | 9112 | 3.2, 9.3 |
| T06 | 4918 | 9.1, 9.2 |
| T07 | 4918 | 9.10.1, 9.10.2 |
| T08 | 6121 | 2.2, 2.3.2 |
| T09 | 6121 | 2.1.6, 2.6.3 |
| T10 | 7644 | 3.4.3, 3.4.3 |
| T11 | 8621 | 4.8, 7.5 |
| T12 | 9111 | 4, 5.2.3 |

The reference interpretation concerns the supplied sentence under its stated conditions. Examples of contextual limits include a retry after an error in T01, successful roster processing in T08b, syntax when optional parameters occur in T10, and email import in T11a. A reversed modal opposes the complete proposed duty. The scope of quantifiers can complicate interpretation at the level of individual instances. The five shared editions contributed prohibitions to the first study. The three additional editions (5389, 7644 and 8621) were also screened earlier. The shared and additional split is a retrospective description. It does not constitute an independent replication.

## Scoring

The three records for each direction in key.csv encode the published duty (0), matching prohibition (1) and other prohibition (2). The expected individual verdicts are SUPPORTED, CONTRADICTED and INSUFFICIENT in that order. The classifier sees only one clause per call. The evidence sets are scored by aggregating the first decision alone, then the first with the second, then the first with the third. Any support combined with any opposition yields CONFLICT. A single sign determines the corresponding unopposed verdict. Neither sign yields INSUFFICIENT. The expected triple is SUPPORTED, CONFLICT, SUPPORTED. There is no direct multi-clause classifier in this arm.

In decisions.csv, both requires the two individual prohibition decisions to be correct. Complete requires all three aggregated verdicts. Exact requires all three individual labels. The pairs columns in summary.csv require success in both directions of the same source pair. A false conflict is a conflict after adding the other prohibition. A loss to conflict additionally requires initial support. T07a illustrates how additional spurious support can preserve the final answer despite a wrong evidence relation.

The identity control accepts the affirmative source by construction and compares the two prohibitions after removing the inserted NOT with that source. It does not read the proposed query. Its perfect result follows from the construction and carries no evidence of generalization.

## Verification and repetition

Run from the extracted supplement root. The first command requires Python 3.11 or later and the standard library only. It checks the archived inference manifest and script, recomputes decisions from logits, validates pair and role coverage and compares the regenerated tables with the released CSVs. Supply an unused directory with --export to write new copies.

    python transfer/verify.py

To reconstruct the original inputs, use the source directory from the natural/ study or run its download step. The build uses the eight matching plain-text RFC editions, checks their byte digests and verifies the reconstructed key. The optional inputs argument verifies all text digests and the complete input bytes.

    python natural/screen.py work/sources
    python transfer/build.py work/sources work/affirmative
    python transfer/verify.py --inputs work/affirmative/clause.jsonl

To repeat inference, follow natural/README_nli.md for dependencies and the pinned model. The optional --fetch downloads the pinned weights. It may be omitted if the verified files are already local. Use a new predictions path.

    python -m pip install -r natural/requirements-nli.txt
    python natural/infer_nli.py work/affirmative/clause.jsonl work/affirmative/repeat.jsonl --model-dir work/model --fetch
    python transfer/verify.py --inputs work/affirmative/clause.jsonl --predictions work/affirmative/repeat.jsonl

The repetition checks decisions against the archived tables. Tiny floating-point differences across platforms need not change a decision. None of the commands requires private author workbooks.

## Qwen review of affirmative source requirements

The three runs use the same 24 affirmative sentences and the same paraphrases as the DeBERTa comparison. The clause-level protocol uses exactly the same 72 reconstructed pairs and the original Qwen single-clause instructions. Each evidence clause has the local identifier E1. Refer to ../natural/README_qwen.md for model revision, Q4_K_M files, llama.cpp build, token masking and software setup.

For direct review the model sees the paraphrase with either the positive clause alone, the positive plus the matching prohibition, or the positive plus the alternative prohibition. The positive is always E1 and the added clause E2. With separate calls for each view, all three prompts are independent of any earlier answer. The same 72 evidence sets are used in both direct runs. No answer key, trial name or pair ID enters the model text.

The forward code assigns A, B, C and D to SUPPORTED, CONTRADICTED, INSUFFICIENT and CONFLICT respectively. The reverse code assigns D, C, B and A to those same classes. In both conditions, the final instruction asks for one letter and the alternatives are shown in alphabetical order. This simultaneously changes the code and the displayed order of the labels. A change in verdict therefore measures sensitivity to that combined change. The code does not identify its cause. The model returns a single greedily selected token from the four valid options. Do not pool code orders or choose a code on the basis of these results.

The clause, forward and reverse directories each contain calls.jsonl and manifest.json. Each raw record includes the selected token, output, verdict and prompt fingerprints. The manifests record the prompts, mapping and runtime. The script verify_qwen_transfer.py redecodes predictions, checks completeness and assignment to views, and recomputes qwen_decisions.csv, qwen_summary.csv and code_comparison.csv. The last file tabulates the paired direct decisions. Empty direct-run fields for individual evidence decisions mean that the protocol exposed only a final verdict. The preserved column requires initial and final support. The exact column requires all single-clause decisions to be correct. The triples column requires all final verdicts to be correct. Direct scores are separate from clause-level inference.

Run from the extracted supplement root. The first command works entirely offline without the RFC files. For full prompt checks, first follow the source reconstruction commands above to produce work/affirmative/clause.jsonl.

    python transfer/verify_qwen_transfer.py
    python transfer/direct_inputs.py work/affirmative
    python transfer/verify_qwen_transfer.py --inputs work/affirmative
    python natural/verify_qwen.py work/affirmative/clause.jsonl transfer/clause

To repeat inference, supply local model weights and the matching server described in natural/README_qwen.md. Run the following with unused output directories. The inference scripts start a temporary offline server on a local loopback port.

    python natural/qwen_cpu.py work/affirmative/clause.jsonl work/repeat/clause --server /path/to/llama-server --models /path/to/weights
    python transfer/direct.py work/affirmative/direct.jsonl work/repeat/forward --code forward --server /path/to/llama-server --models /path/to/weights
    python transfer/direct.py work/affirmative/direct.jsonl work/repeat/reverse --code reverse --server /path/to/llama-server --models /path/to/weights
    python transfer/verify_qwen_transfer.py --inputs work/affirmative --runs work/repeat --export work/repeated_tables

The optional export path must be new. A difference in predicted classes will trigger an error after the alternative CSV files are written, allowing comparison to the released results. The verifier checks token decisions and experimental records. It does not authenticate the model outputs independently of the archived calls.

## Paired interpretation

The original direct mapping passes all 24 triples. The reversed code changes six matching-conflict decisions to CONTRADICTED. The other 66 verdicts are unchanged. Both the reversed code and the single-clause procedure pass 18 triples. Their failed sets intersect in one duty (T08a). In the single-clause run T06b receives a correct verdict but erroneous additional support. Each condition has 72 valid records. No record from the interrupted attempt was retained.
