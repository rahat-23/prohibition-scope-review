# Participant direction in affirmative protocol excerpts

This subset covers the 12 verbatim pairs in Appendix A. Each pair contains a published sentence and a constructed reversal. The expected labels describe what follows from that sentence alone. They are reference labels for the benchmark. Both directions of a pair share the original sentence as evidence.

- `reference.json` contains the 12 source sentences, constructed reversals, reference labels, direction categories and source locations.
- `screening.csv` identifies the 61 candidates in document order. The selection retained 12 candidates, excluded 43 and set aside six under a four-pair document cap. A digest identifies each sentence without reproducing the 49 unselected sentences. Paragraph starts use one-based line numbers.
- `baseline_predictions.json` contains the 48 archived decisions of the two rules for the 24 queries. The main analysis recalculates them from the test inputs.

The offline analysis checks the labels, selection counts, sentence digests and predictions. The source verification below additionally reconstructs the candidate screen. Screening outcomes and the constructed reversals are fixed inputs.

## Optional source verification

Use the [six publisher URLs and SHA-256 digests](../sources.csv) to obtain the exact plain-text editions. Save their original bytes in one directory using the numeric filenames in that table. From the repository root run the following commands with Python 3.12 and assertions enabled.

    python probes/protocol/verify_sources.py PATH_TO_6_FILES
    python reproduce.py --protocol-sources PATH_TO_6_FILES

The first command checks all six source digests and compares the 61 reconstructed sentences and 12 selected originals with the released records. The second checks the editions and the separate DHCP example as part of the offline analysis. Use the RFC editions in the manifest even where later editions exist.
