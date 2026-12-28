# Reconstructing the controlled test

The benchmark uses authored rules for six fields of a requirement. The generator is independent of human assessments. Running the following from the repository root regenerates the stimuli and reference verdicts in memory.

    python -c "from frozen import study; x, y = study(); print(len(x), len(y))"

The original seed 2026110303 creates two development worlds and twelve test worlds. The generator checks the grammar and verifies all 224 cases and their answers against the original digests in protocol.json. The analysis selects the 192 test cases. No separate answer file, checkpoint archive or runtime log is required.

## Data dictionary

- **protocol.json** records the prompts, seed, input and answer digests, model identifiers, revisions, generation settings and bootstrap count.
- **predictions.csv** contains one verdict per test case and method, giving 1,344 rows for seven methods.
- **decisions.csv** contains 864 initial model decisions, comprising two models with 192 direct and 240 clause decisions each. Each row identifies the model, review procedure, case, clause when applicable, prompt digest and parsed prediction. The exact flag is one when trimming surrounding whitespace yields exactly one allowed response. The label_hits field lists distinct permitted labels detected as whole words in the output. An empty field denotes no label hits.
- **summary.csv** and **paired_method.csv** retain the original test counts, macro F1 values and paired bootstrap estimates used in the manuscript checks.

The initial FP16 parser sensitivity analysis operates on label hits. It can distinguish a single label in a longer response from conflicting or missing labels. Free-form continuations are excluded, so readers cannot test a different tokenizer against the original FP16 strings. The FP32 analyses use the separate paired archive. The synthetic reference key is generated locally and only used by the scorer.
