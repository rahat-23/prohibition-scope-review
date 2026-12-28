# Sensitivity to threshold choice

Run python -B scores.py to reconstruct the two CSV files from the 36 paraphrased duties. The analysis is retrospective. It uses no new inference or author forms. The 18 source pairs belong to eight RFC editions.

In thresholds.csv, rank compares two scores and held counts duties for which both thresholded decisions are correct. Training uses the other seven RFCs and maximizes the number of correct individual decisions at candidate midpoints and two outer values, breaking ties towards the smallest cutoff. observed replaces midpoints by observed training scores. The two whole_pairs counts require both duties of each pair to pass.

For a matching score a and a comparison score b, a cutoff t succeeds exactly when b < t <= a. A common cutoff can satisfy at most the largest number of overlapping such intervals. Testing all distinct observed scores and a value above the largest covers all possible outcomes. The code checks the same maximum on a midpoint grid. The comparison is repeated with one cutoff per document, source pair and individual duty. The extra freedom can only increase or preserve the attainable count. Each per-duty optimum is equivalent to a correct ranking.

The maximum columns and the example thresholds in groups.csv use the evaluation labels in hindsight. They characterize these fixed scores. They are not predictive estimates and do not constitute trained alternatives. Only held and observed with their associated source-pair aggregation use held-out documents.
