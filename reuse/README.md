# Evaluating another reviewer

These tools use Python 3.10 or later and the standard library. Run the commands from the extracted Online Resource 1 directory. Leave the nested archives intact. No network, model weights or GPU are required to export or score the cases.

## Export

    python reuse/three_views.py export review_inputs.jsonl

The output file must be new. It contains 72 UTF-8 JSON lines in a reproducible shuffled order. Each record has an opaque outer `id`, a `query` and an `evidence` list. Each clause retains its original local ID, text and position. The file omits the reference labels and the links between views.

Give the reviewer only the exported inputs and task instructions, such as the system and direct instructions in Exact_Prompts.txt. Keep these notes, the source package and the example predictions with the evaluator. Present each query with its own evidence in isolation. Retain the outer ID for matching results and omit it from the review prompt. Use the local IDs inside the evidence as supplied. Record the model version, prompt and generation settings for a new automated run.

## Score

Write one JSON object per input in a UTF-8 file, in any order. The following illustrates the format using a fictitious ID.

    {"id":"0123456789abcdef01234567","verdict":"SUPPORTED"}

Use the exact exported ID once per input. The scorer accepts SUPPORTED, CONTRADICTED, CONFLICT and INSUFFICIENT after trimming surrounding whitespace. ABSTAIN records an abstention. Missing, non-string, lowercase or otherwise malformed verdicts count as invalid. Both abstentions and invalid verdicts count as errors. Missing, duplicate or unknown IDs stop scoring, as do unreadable JSON records and duplicate fields. Empty lines are ignored.

    python reuse/three_views.py score predictions.jsonl

The JSON output gives counts for all 24 three-view tests and separately for 12 role and 12 action changes. In each test a duty alone calls for SUPPORTED. Adding a matching prohibition changes that verdict to CONFLICT. Adding a prohibition on the opposite transfer or another operation instead leaves the duty SUPPORTED. Each position is counted separately. The support_preserved count requires a supported verdict on the duty alone and on the compatible addition, as in Table 3. Only a test with all three verdicts correct contributes to `all_three_correct`. The total count of correct individual verdicts uses 72 views.

## Reproduce two examples

    python reuse/examples.py example_runs
    python reuse/three_views.py score example_runs/qwen_items.jsonl
    python reuse/three_views.py score example_runs/phi_direct.jsonl

Use a new output directory. The script reads archived constrained FP32 predictions from the nested paired archive, checks how the scorer handles invalid submissions and verifies both results. Qwen item-wise classified 48 of 72 views correctly and completed zero of 24 tests. Phi direct classified 49 of 72 views correctly and completed two of 24 tests. This check reuses predictions and performs no model inference.

## Interpretation

These are selected views of existing scenarios from the 192-view controlled evaluation. Each test shares a query and positive clause. The local ID of the prohibition changes between the two additions and its position changes in 15 tests. The task treats deliver and transmit as distinct operations. The authored vocabulary repeats across cases. Opaque IDs omit explicit group links, but similar text can still reveal related examples and the source labels are public. This is a reproducible diagnostic, unsuitable as a secret holdout. The scorer measures final verdicts only. For clause decisions and the review of signed evidence, consult the full analysis.
