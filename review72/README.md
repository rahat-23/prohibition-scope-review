# Assessing the scope of published prohibitions

Both authors independently assessed the same 72 comparisons. Each of 36 paraphrased duties appeared once with its matching prohibition and once with the other prohibition in the same source pair. Reversing the roles of the clauses gives four comparisons per source pair. There are 18 source pairs from eight RFC editions. Each of the 144 verdicts belongs to one of the 72 comparisons. Observations within pairs and documents are related.

## Review task

The two forms used the same shuffled order. For each passage and proposed duty, the instruction was to use only the supplied passage and consider the action, parties, object and conditions. Equivalent wording could express the same duty. Each author selected a verdict and supplied a reason. A separate question asked whether more context was needed. A YES called for the missing information to be stated. The forms contained neither the reference verdict nor the item-level model prediction. Aggregate findings were already available. The authors knew the study design.

- SUPPORTED means the passage requires the proposed behavior or property.
- CONTRADICTED means the passage explicitly prohibits it.
- CONFLICT requires both under the same conditions.
- INSUFFICIENT means the passage neither requires nor prohibits the proposed requirement.

The AI-assisted construction key predates model scoring. This later check concerned only the single published prohibitions tested against paraphrases. Literal rewrites, constructed positive controls and combinations of clauses were outside its scope. The earlier 48 affirmative queries are documented in a separate directory.

## Grouped analysis

From the root of the extracted supplement run the following command with Python 3.10 or newer.

    python review72/verify.py

The file grouped.csv cross-tabulates the construction key, the two verdicts and the two context answers. A and B are form codes. Raw forms, explanations and per-author item records are omitted. The public script checks the grouped distribution against the counts in natural/key.csv. It cannot authenticate the original private workbooks. For each comparison of raters, observed agreement is the diagonal fraction. Expected agreement is the sum of the products of corresponding marginal proportions. Unweighted Cohen’s kappa is the difference between observed and expected agreement divided by one minus expected agreement.

Agreement on verdicts was 72/72, with equal counts of CONTRADICTED and INSUFFICIENT, expected agreement 0.50 and kappa 1.00. Both authors matched the construction key on all 72 comparisons. Context agreement was 36/72, expected agreement 0.50 and kappa 0.00. A used NO throughout. B used YES exactly on the 36 INSUFFICIENT comparisons. Dropping any comparison flagged by either author leaves zero complete two-clause comparisons for a duty. The paired success rate would be undefined. All comparisons were retained.

The complete concordance with the key makes the archived key interchangeable with either set of verdicts on this subset. The script recomputes correct individual, duty and source-pair counts from the saved model outputs. A retrospective analysis aligns the two models by duty and counts overlaps in joint successes and erroneous objections. Both models succeeded on 10 duties, only DeBERTa on 6, only Qwen on 3 and neither on 17. Both objected to the comparison prohibition on the same 13 duties. These counts describe this sample.

## Optional verification by the authors

On a private copy with openpyxl installed, the authors can also check the two original workbooks in A, B order.

    python review72/verify.py --workbooks A.xlsx B.xlsx

This mode checks coverage, passage and query digests, allowed values, nonempty explanations and agreement with the grouped file. The optional argument --export new_counts.csv creates a new grouped table from both workbooks. It leaves the released file unchanged. Keep workbooks and explanations out of public archives.
