# NLI baseline

The public [model card](https://huggingface.co/cross-encoder/nli-deberta-v3-small) describes the DeBERTa-v3-small cross-encoder trained on SNLI and MultiNLI. We use its unquantized ONNX export from revision fa2804872c3b4bd748f38c0185cc85775361e735. The script verifies all three artifact checksums, including the tokenizer. Weights are retrieved from the publisher and are not bundled here.

Use Python 3.12 in a clean environment. Install the pinned inference dependencies and run the following commands with an unused output name.

    python -m pip install -r requirements-nli.txt
    python infer_nli.py work/inputs.jsonl reproduced.jsonl --fetch --model-dir model

The optional --fetch flag downloads the three pinned public files once from Hugging Face. It never uploads examples. For offline use, copy config.json, tokenizer.json and onnx/model.onnx into model/ with filenames config.json, tokenizer.json and model.onnx. Omit --fetch.

The UTF-8 input file contains one JSON object per line with three nonempty string fields. Each id must be unique. The evidence is the premise and the query is the hypothesis. The protocol extension uses affirmative proposals. The controlled runs compare the original query frames with a declarative rewrite. The system sees each passage-query pair independently with the release tokenizer and its special tokens. It uses no demonstration, task tuning, candidate labels, generation or threshold. Padding and truncation are disabled. A pair exceeding 512 tokens stops the run.

The script writes the full logits keyed by contradiction, entailment and neutral, followed by the winning NLI label and its mapped verdict. Their corresponding verdicts are CONTRADICTED, SUPPORTED and INSUFFICIENT. An exact tie is resolved by taking the first maximum in that order. Three-way NLI offers no CONFLICT label. In particular, a contradiction score need not mean that the premise expresses a normative prohibition. This comparator measures the behavior of an existing inference model under an explicit task mapping.

The accompanying manifest records software versions, execution settings and file digests. Logits can vary slightly with platform and CPU implementation. Compare verdicts by id and use a numeric tolerance when comparing floating-point scores.
