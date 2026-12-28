# Direct verdicts under four answer legends

This exploratory analysis holds the same 72 inputs fixed across four prompts for Qwen2.5-7B-Instruct. Each duty has a supporting sentence alone, then the same sentence with a matching or a comparison prohibition. The expected verdicts are Supported, Conflict and Supported. All 24 duties come from the same 12 source pairs in eight RFC editions as the affirmative follow-up. No extra requirements or human judgments were added. The material supplied to the model contains no answer key.

## Prompt design

Each cell name identifies the letter assignment first and the displayed order of the four verdicts in the legend second. F means original and R means reversed. The original verdict order is Supported, Contradicted, Insufficient, Conflict. The four-letter strings in the last column refer to the order of the letters on the screen.

| Cell | Letters assigned to those four verdicts in original order | Displayed verdict order | Letters in display order |
| --- | --- | --- | --- |
| FF | ABCD | Original | ABCD |
| FR | ABCD | Reversed | DCBA |
| RF | DCBA | Original | DCBA |
| RR | DCBA | Reversed | ABCD |

FF and RR are the earlier direct runs in transfer/forward and transfer/reverse. After observing their difference, we ran the two other cells for all 72 inputs each. FR is in presentation/forward and RF in presentation/reverse. The new runner changes the sorting direction of the four mapping lines. The definitions in the preamble and the closing instruction to select A, B, C or D are unchanged, as are the evidence, local IDs, model files, server build, legal tokens and decoding settings. The grammar enumerates the same four tokens in the order dictated by the assignment. Calls contain no prior conversation and use the same prompt-prefix cache setting. The two new runs used separate local servers concurrently.

A change to either factor while holding the other fixed necessarily changes the direction of the displayed letter sequence. Differences characterize these particular presentations. They do not identify a unique internal reason for a preference. Only two orders and two assignments were tested. The 288 outputs are repeated decisions for 24 duties. Counting them as independent requirements would inflate the sample size. The construction and validation limits in transfer/README.md apply here as well.

## Recompute archived results

From the extracted supplement root, run with Python 3.12 and the standard library.

    python presentation/verify.py

The verifier checks all four manifests, token IDs, letter-to-verdict translations, case coverage and presentation legends. It then reconstructs three files.

- summary.csv gives counts for each presentation. pairs_complete requires both directions of a source pair to pass all three tests.
- duties.csv records the three decoded decisions for each of the 24 duties in each presentation.
- comparisons.csv counts discordant verdicts and changes in complete triples. Each row compares its first cell with its second. A duty can change verdict without changing its pass status.

For full prompt checks, first reconstruct the inputs following transfer/README.md. With the RFC files already in work/sources and an unused output folder, run the following commands.

    python transfer/build.py work/sources work/affirmative
    python transfer/direct_inputs.py work/affirmative
    python presentation/verify.py --inputs work/affirmative

This also checks each prompt and message digest, using the source editions, paraphrases, mapping legend and ChatML template.

## Repeat the two additional runs

Use the pinned model and runtime in natural/README_qwen.md. Supply an unused folder for each run. The two commands can run separately. Keep local server logs private because they may contain system paths.

    python presentation/descending.py work/affirmative/direct.jsonl work/repeat_extra/forward --code forward --server /path/to/llama-server --models /path/to/weights
    python presentation/descending.py work/affirmative/direct.jsonl work/repeat_extra/reverse --code reverse --server /path/to/llama-server --models /path/to/weights
    python presentation/verify.py --inputs work/affirmative --runs work/repeat_extra --export work/new_tables

The final command writes all three recomputed tables to a fresh folder and compares them with the archived tables. A mismatch raises an error after export. Hardware and floating-point differences can affect the greedy decision. The verification checks internal consistency and does not independently establish the correctness of the underlying assumptions about requirement scope.
