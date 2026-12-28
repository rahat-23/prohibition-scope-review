# Qwen single-clause extension

The extension uses the official [Qwen2.5-7B-Instruct-GGUF release](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct-GGUF/tree/bb5d59e06d9551d752d08b292a50eb208b07ab1f) in Q4_K_M and the [llama.cpp b13638 release](https://github.com/ggml-org/llama.cpp/releases/tag/b13638). It is a separate CPU configuration. The earlier paired FP32 evaluation used different quantization, runtime and text instructions.

## Scoring an input

Each JSON line contains an outer `id`, a positive requirement in `query`, and one clause in `evidence`. The runner never sends the outer ID or grouping information to the model. It always uses the local evidence ID E1. It reads extension_system.txt and extension_instruction.txt after dropping one file-final line feed. The user message consists of the instruction followed by `\nINPUT:\n` and canonical UTF-8 JSON with sorted keys, no added spaces and no ASCII escaping. The runner uses the Qwen ChatML template with a system turn, a user turn and an empty assistant prefix. Each call has its own complete prompt. The single local slot reuses matching token prefixes, with no prior conversational turns in the next prompt.

The runner uses greedy sampling at temperature zero and a grammar that accepts only the tokenizer's canonical token sequences for SUPPORT, OPPOSE and IRRELEVANT. The three legal first tokens are distinct. We classify with one greedy masked token and a 4,096-token context limit. The observed token ID maps to a label directly. ID 50 (S) selects SUPPORT, 3067 (OP) selects OPPOSE and 2801 (IR) selects IRRELEVANT. The raw text records only that first token. There is no scoring over the complete label sequence. We selected this implementation after checking the runtime on three unrelated toy inputs. Model decisions from the toy inputs are excluded. The run processes the 108 paraphrased inputs in ascending order of evidence, query and outer identifier, using no reference labels. The script rejects truncated inputs. An unrecognized output is recorded as invalid. For a single clause the three labels yield SUPPORTED, CONTRADICTED and INSUFFICIENT, respectively. This arm cannot directly predict a two-clause conflict. Combining its judgments is a separate operation.

## Verify archived records

Use Python 3.11 or later. Run from the directory containing qwen_cpu.py and verify_qwen.py. Substitute the input and result paths and, if necessary, supply `--prompts /path/to/instructions`. The verifier needs only the standard library. It checks case identity, input content and order, model and script hashes from the manifest, exact prompt hashes, raw outputs, recorded token sequences and the verdict mapping. These checks verify record consistency. They do not establish exact numerical replication on other systems.

    python verify_qwen.py work/paraphrase.jsonl .

## Rerun with local weights

Use the source release materials and their applicable terms. The two weight filenames and SHA-256 checksums are given in qwen_cpu.py and the manifest. Put both in one directory. Use the verified upstream CPU binaries, retaining the shared libraries in the release directory. The original binary release was llama-b13638-bin-ubuntu-x64.tar.gz, SHA-256 62c807f09f4450e346cbd288115e13950ff49f4ff8ad6bf86650ed4eb7aa09e4. Files for model weights and the runtime are excluded from the study archive.

    python qwen_cpu.py work/paraphrase.jsonl new_run --server /path/to/llama-server --models /path/to/weights
    python verify_qwen.py work/paraphrase.jsonl new_run

The runner verifies the model files before starting a temporary loopback-only process in offline mode, using three CPU threads and one slot. It writes manifest.json, calls.jsonl and local.log to a new directory. The archived calls contain raw first-token text, token IDs, validity, verdicts, timings and input digests. Machine-local process logs are unnecessary for offline verification. Use the same input ordering, executable and CPU settings for reproduction. Floating-point reductions and batching can vary across machines.
