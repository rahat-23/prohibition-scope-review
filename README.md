# A Contrastive Test for Misapplied Prohibitions in Automated Requirements Review

**Replication package** · Rahat Izhar and Shahid Nazir Bhatti

A review tool should flag a prohibition that conflicts with a requirement and leave the same requirement intact when a similar prohibition governs a different action or party. This package tests both decisions together. It includes the test cases, archived model decisions, scripts and aggregate author assessments.

## Quick start

Download and extract this repository or clone it to a writable directory. From the folder containing this README, run the following command with Python 3.12. The default check uses only the standard library and works offline. Leave assertions enabled.

    python reproduce.py

The last line should read **All requested checks passed. No model inference performed.** The script verifies file hashes, recomputes results from archived predictions in a temporary copy and compares them with the released tables. The checks require no GPU, model downloads, credentials or private workbooks.

| Research question | Data | Results |
| --- | --- | --- |
| Does the reviewer detect the conflict and preserve support? | 192 controlled views including 24 complete tests | [Triple scores](analysis/addition_summary.csv) |
| Which clause caused the conflict alert? | Clause decisions and replay on controlled views | [Clause audit](clause_audit/clause_summary.csv) and [replay](analysis/replay.csv) |
| Does a high ranking identify a genuine objection? | 36 duties paired with published prohibitions | [Ranking](natural/results/ranking_summary.csv) and [classification](natural/results/scores.csv) |
| How does a common cutoff affect independent clause decisions? | 36 duties from 18 pairs in 8 RFCs | [Threshold sensitivity](addenda/thresholds.csv) and [grouped results](addenda/groups.csv) |
| Does the answer format change a direct verdict? | 24 published duties in four response formats | [All four Qwen formats](presentation/summary.csv), [paired changes](presentation/comparisons.csv) and [clause decisions](transfer/qwen_summary.csv) |
| Which prohibitions apply in the specified operating state? | 48 synthetic duties from 12 transfer descriptions | [Conditional decisions](stress/summary.csv), [complete duties](stress/totals.csv) and [token control](stress/control.csv) |

## Additional analyses

The default command checks the following analyses offline. Each study reuses inputs across experimental conditions. The number of model calls exceeds the number of distinct requirements.

### Section 6.4 · How the cutoff is chosen

[Threshold analysis](addenda/README.md) compares ranking, independent binary decisions and the best joint count obtainable with hindsight. On 36 paraphrased duties DeBERTa ranked the applicable clause first 35 times. The cutoff trained on the other seven documents classified both clauses correctly for 20 duties. A single cutoff chosen on the entire evaluation set could achieve at most 22. Allowing one per document raised the in-sample maximum to 32. Only the held-out calculation tests transfer to an unseen document.

### Section 7 · Four ways to present the verdicts

The [answer format experiment](presentation/README.md) crosses the letter assigned to each verdict with the order of the four descriptions. The two added conditions supply 144 new direct calls on the same 72 inputs. In total there are 288 direct decisions and 72 clause decisions for Qwen in the affirmative follow-up.

| Letter assignment | Verdict order | Complete duties | Complete source pairs |
| --- | --- | ---: | ---: |
| Original | Original | 24/24 | 12/12 |
| Original | Reversed | 24/24 | 12/12 |
| Reversed | Original | 24/24 | 12/12 |
| Reversed | Reversed | 18/24 | 7/12 |

All six changed verdicts moved from Conflict to Contradicted. Changing either factor alone also reverses the displayed letter sequence, so these outcomes cannot establish a general preference for a particular letter or position.

### Section 8 · Zero, one or two applicable prohibitions

The [conditional test](stress/README.md) uses 384 single-clause and 768 paired inputs for DeBERTa. The reference set follows from the two component states in each generated duty. When neither prohibition applied, the model predicted contradiction in 191 of 192 repeated presentations. See the [generator](stress/generate.py), [per-case results](stress/scores.csv) and [separate check using the rendered text](stress/parse_check.py).

The additional studies use no new human judgments. They describe controlled cases and selected specifications. Their proportions do not estimate the prevalence of false alerts in deployed systems.

## Optional checks

    python -m pip install matplotlib==3.10.8
    python reproduce.py --figures

This regenerates three PDF figures in a temporary directory and compares them with [the originals](journal_figures/). PDF bytes can depend on fonts and plotting versions. To retain regenerated files, use the individual plotting commands below on a working copy.

For the two studies using published prohibitions and affirmative requirements, use the [12 RFC editions](natural/documents.csv) as explained in [source reconstruction](natural/README.md). For the earlier protocol probe, obtain the [six historical editions](probes/sources.csv). Save the original text bytes under the indicated numeric filenames, such as 8415.txt. The switches work separately or together.

    python reproduce.py --sources PATH_TO_12_FILES --protocol-sources PATH_TO_6_FILES

The six earlier texts are omitted from the public files. The protocol option verifies their digests, reconstructs the 61-candidate screen and matches the DHCP excerpt to its source. See [protocol selection](probes/protocol/README.md).

This repository includes grouped author assessments for the [48 affirmative queries](review/README.md) and [72 duty–prohibition comparisons](review72/README.md). Original response forms, comments, item-level author records and personal correspondence are excluded. The grouped checks reproduce reported agreement and sensitivity results. They cannot independently authenticate the private forms.

## Inference and archived notebooks

For a new inference run, see the [DeBERTa instructions](natural/README_nli.md), [Qwen instructions](natural/README_qwen.md) and [affirmative follow-up](transfer/README.md). Model weights and runtime binaries are separate downloads. The paired FP32 notebook and the earlier Qwen and Phi pilot use local subdirectories under `replication_runs/`. Use a fresh directory for a new configuration. Saved predictions remain separate in the [paired experiment](paired/).

## Evaluate another reviewer

The contrastive test uses three inputs per duty. The duty alone should be supported, a matching prohibition should create a conflict, and an inapplicable prohibition should preserve support. This subset contains 24 tests, 12 with reversed participants and 12 with different actions. Its 72 views belong to the original 192-view study.

Run the following commands in this directory to export a shuffled file with no reference labels or explicit group identifiers, or to reproduce two illustrative scoring runs from archived predictions. Use new output paths. The full supplement includes the key. Only the exported input file and task instructions are intended for a new reviewer. See reuse/README.md for the prediction format and scorer.

    python reuse/three_views.py export review_inputs.jsonl
    python reuse/examples.py example_runs
    python reuse/three_views.py score example_runs/qwen_items.jsonl
    python reuse/three_views.py score example_runs/phi_direct.jsonl

## Reproduce the controlled experiment and affirmative probes

Keep the nested result archives intact in a writable working copy. Run these commands from the directory containing this README. The checks require Python 3.12 with assertions enabled. They use the standard library and do not need network access, a GPU or downloaded model weights. The scripts regenerate the derived data and preserve the source archives.

    python verify.py
    python verify_frozen.py
    python analyze.py
    python verify_additions.py
    python verify_review.py
    python review72/verify.py
    python sensitivity.py
    python transfer/verify.py
    python transfer/verify_qwen_transfer.py
    python presentation/verify.py
    python stress/check.py
    python stress/control.py
    python stress/parse_check.py
    python check_results.py

After analyze.py, run the following with Matplotlib installed to rebuild the two vector figures in journal_figures/.

    python plot_results.py

## Reproduce the extended study

Run these commands after the preceding checks. Python 3.12 and the standard library suffice to score the archived decisions. Matplotlib is needed only for plotting. Use a clean extraction for repeat checks.

    cd natural
    python score.py
    python ranking.py
    python plot_external.py
    cd controlled
    python build.py
    python declarative.py
    python score.py
    python score.py --declarative
    python compare.py
    python check_aggregation.py
    cd ../..
    python addenda/scores.py

In natural/ and transfer/, DeBERTa was evaluated on 480 controlled inputs in two formats, 216 inputs starting from published prohibitions and 72 inputs starting from published affirmative requirements. Qwen CPU runs in those directories cover 108 inputs starting from published prohibitions and 216 additional reviews of originally affirmative requirements (72 clause decisions and two sets of 72 direct decisions). The two direct codes repeat the same comparisons. The remaining 144 Qwen calls are in presentation/, and the separate 1,152 DeBERTa calls on generated conditions are in stress/. See transfer/README.md for the protocol and reconstruction instructions. Each evaluation is one model input. Related clauses, controls and variants recur across inputs. Reconstructing source texts and repeating inference are separate operations documented in natural/README.md. The authors independently assessed 72 comparisons between paraphrased duties and published prohibitions after extension scoring. Grouped results and checks are in review72/. These comparisons are separate from the 72 controlled views used by the reusable scorer, and from the 48 earlier affirmative queries in review/.

## How the manuscript maps to the data

- Table 1 is a literature comparison. It contains no new model scores.
- Table 2 describes the four families in the controlled design. The [controlled generator](frozen/benchmark_v3.py) regenerates stimuli and the scoring key from seed 2026110303. The checks verify both digests before using the 192 test views. The raw files retain the experimental terminology “base” (scenario) and “itemwise” (clause-level).
- Figure 1 abbreviates the evidence-change scenario for Onyx Console 001. The plot checks duties, directions and predictions against the source files.
- Table 3 uses analysis/addition_summary.csv. In analysis/addition_views.csv each record contains the three case IDs, verdicts, type of change and order information. The verifier checks that the original positive clause, its ID and the query remain identical. The negative ID changes for all 24 tests. The positive and negative clauses exchange position in 15 tests.
- Table 4 uses clause_audit/clause_summary.csv, selecting distinct prompts under FP32 constrained decoding. The corresponding clause_calls.csv contains individual occurrences, local IDs and message digests. Identical prompts within a run count once. This grouping retains dependencies between related messages.
- Table 5 uses analysis/replay.csv. The file analysis/replay_views.csv provides the observed and recomputed verdict, the reference label and indicators of losses and recoveries for each view. The reference mask uses known applicability labels to remove inapplicable prohibitions. The all_negative control removes all prohibitions. These calculations reuse saved decisions.
- Figure 2 uses analysis/methods.csv. The word-count partition is in analysis/partition.csv and its finite-sample bounds are in analysis/bounds.csv. The four representations use unordered clause word counts (bags), clause order (order), word counts tied to clause identifiers (ids), or token coverage and negation indicators (tests). In cases.csv a nonempty pair_id identifies a pair with equal representations. The 36 pairs in this comparison and the 36 distinct prompts containing inapplicable prohibitions in Table 4 count different units.
- Table 6 uses analysis/methods.csv. The run codes initial, free, fixed and posthoc denote the initial FP16 configuration, unrestricted FP32, constrained FP32 and retrospective rules. F1 is expressed as a percentage. Selected bootstrap statistics are in [the initial paired comparisons](frozen/paired_method.csv). Other outputs cover class totals, empty inputs, results by world, omitted worlds and paired comparisons.
- For the additional DeBERTa rows in Tables 3 and 6 see natural/controlled/results/ and natural/controlled/results_declarative/, specifically addition_summary.csv and methods.csv. The case-level change analysis uses paired_frames.csv and compatible_clauses.csv in natural/controlled/.
- Table 7 uses natural/results/scores.csv. The unit is the proposed duty, except in the Pair column. Figure 3 uses natural/results/ranking_check.csv, decisions.csv and the ordering in natural/anchors.csv. The sample is purposive. The construction key was prepared with AI assistance before scoring. Each author independently matched it on all 72 comparisons involving paraphrased duties and published prohibitions. The author assessment did not cover the literal versions or counterfactual affirmative controls. The joint distribution of model successes and shared objections by document is a retrospective comparison reproduced by review72/verify.py. The Qwen CPU configuration is also used for the separate follow-up in Table 8.
- The rank-conditioned error breakdown and four exclusion checks in Section 6.4 use sensitivity.py. Use --inputs PATH to validate the lexical screen against reconstructed paraphrase.jsonl.
- Table 8 uses transfer/summary.csv and transfer/decisions.csv for DeBERTa, and transfer/qwen_summary.csv and transfer/qwen_decisions.csv for Qwen. The original two letter codes are cross-tabulated in transfer/code_comparison.csv. All four formats are recomputed in presentation/summary.csv. The 24 affirmative requirements in this analysis are separate from the earlier queries in the appendix. The models, construction control and supporting source metadata are explained in transfer/README.md.
- Table 9 and Section 8 use stress/summary.csv, stress/totals.csv and stress/control.csv. The finite-state reference labels come from the generator. The two premise orders are repeated presentations. See stress/parse_check.py for both order comparisons on the rendered text.
- Table 10 uses analysis/rfc_pairs.csv. The verbatim queries and their reversals have RFC identifiers. The paraphrase identifiers para01 through para12 follow the order of fresh/input.json. The review/ directory supplies the task instructions, grouped counts and agreement analysis. See review/results.txt for the full cross-tabulation, context flags and sensitivity analysis. The source-based reference key remains unchanged. This directory concerns the 48 affirmative protocol queries only.
- The DHCPv6 example in analysis/worked_example.json is an illustration outside the aggregate results. The four-pair pilot in analysis/balance.csv reuses one TURN pair and is separate from the other protocol samples. The [six-document screen](probes/protocol/) includes the retained evidence, reverse queries and decision codes.

## Version and provenance

The [earlier snapshot](https://github.com/rahat-23/prohibition-scope-review/tree/ba09936c3e5f1e371a4392e258fe8e30ae840198) precedes the threshold, answer-format and operating-state extensions. For a reproducible citation, use the permanent link to the specific commit you evaluated. The package includes [citation metadata](CITATION.cff) and [SHA-256 checksums](SHA256SUMS) for all other files.

### Limitations

The [controlled experiment](frozen/) includes the generator, prompts, test decisions and aggregate results. The initial FP16 parser check uses exact-match indicators and distinct label hits. Free-form FP16 continuations are excluded. See [the data dictionary](frozen/README.md). The paired/ directory contains the FP32 notebook and archived controlled and RFC responses with environment records. Exact_Prompts.txt gives the original model instructions. The additional CPU instructions are in natural/extension_system.txt and natural/extension_instruction.txt. The two FP32 arms use the same quantized model revisions and differ in permitted continuations. The initial implementation also differs in computation, software and generation path. Only transcript counts are available for the initial direct RFC model run. The FP32 repeat has saved calls.

The original experiment predates the triple scoring, representation bounds, diagnostic replay and blinded co-author comparison. Those retrospective calculations use stored model calls. The additional inference runs in natural/, transfer/, presentation/ and stress/ are separate. Earlier probes and plots are retained under probes/, figures/ and S1_Additional_Diagnostics.pdf for provenance. Their internal numbering belongs to those materials. The grouped results of a blinded co-author assessment of 48 queries are documented in review/. The author assessment of the newer paraphrased comparisons is documented separately in review72/. The manuscript describes AI assistance with data preparation, code, analysis and writing.

Source standards and third-party materials retain their original terms. The judgments and authored alterations are research annotations. Refer to the relevant RFC edition for the normative specification.
