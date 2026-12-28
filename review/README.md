# Blinded review of RFC queries

A co-author judged 48 shuffled items without seeing the reference labels or predictions. The form displayed an item ID, an excerpt and a proposed duty. It omitted the source locator, pair identifier, direction and sample name. The authors confirmed blinding. The released counts allow readers to recompute agreement and sensitivity. They cannot authenticate individual responses or establish how the reviewer completed the form.

## Instructions displayed to the reviewer

> Judge each proposed duty using only the passage shown. Record one verdict and a brief reason per item.
>
> Identify who acts, what they must do, who receives it and any stated conditions. A question asks whether the duty holds. For a declarative query, assess the duty it states. If several actions occur, assess the main mandatory transfer while respecting its conditions.
>
> Use only the supplied text. If essential context is missing, choose the verdict the passage itself warrants and flag the item. Explain what information you would need. Judge each item independently without consulting other sources, other reviewers, or AI tools.

| Verdict | Definition on the form |
|---|---|
| SUPPORTED | The passage establishes this duty. |
| CONTRADICTED | The passage explicitly prohibits this duty. |
| CONFLICT | The passage both requires and prohibits the same act under the same conditions. |
| INSUFFICIENT | The passage neither establishes nor prohibits this duty. |

The checkbox read “Additional context is needed to resolve this item.” All 48 judgments included a reason. The release omits the completed forms, free text, shuffled identifiers and individual judgments.

## Reproducing the grouped results

From the project root, run `python analyze.py` and then `python verify_review.py`. The latter uses only the standard library and writes `review/results.txt`. Both steps are also part of `python reproduce.py`.

- `grouped.csv` counts pairs by wording, archived reference labels, blinded labels and number of context requests within the pair. Each pair has an original query and a query with participants reversed.
- `excluded_predictions.csv` counts each rule’s paired predictions for the subset of paraphrased pairs with context requests. All pairs in this subset share a single pattern of reference and blinded labels. The remaining pairs have identical reference and blinded labels.
- `analysis/rfc_pairs.csv` supplies the full prediction distribution for each rule. The verifier subtracts the grouped subset distribution from the full distribution and checks that no count becomes negative. It scores the resulting groups under the original and blinded labels and again after excluding the subset.

## Interpretation

We retain every judgment for agreement. For unweighted Cohen’s kappa, expected agreement is the sum of products of corresponding marginal proportions. Only SUPPORTED and INSUFFICIENT occur here. Both queries share a source passage, so agreement is descriptive and concerns only the affirmative query pairs.

The two rules were evaluated on the paraphrases. A complete pair requires two correct decisions. Each abstention counts as a mismatch. The blinded labels coincide across both directions for the two excluded pairs, so matching both labels on those pairs does not demonstrate sensitivity to direction.
