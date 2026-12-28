"""CPU inference for a fixed natural language inference cross-encoder.

Inputs are JSON lines with id, evidence and query strings. No labels are read.
The optional --fetch downloads only pinned public model files. Inputs remain local.
"""
import argparse
import hashlib
import json
import platform
import shutil
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import onnxruntime as ort
import tokenizers

MODEL = "cross-encoder/nli-deberta-v3-small"
REV = "fa2804872c3b4bd748f38c0185cc85775361e735"
FILES = {
    "config.json": "885d0dceae8fa5c136da9209121ec9eb11160488e840de3bc1f29353674e5712",
    "tokenizer.json": "5124ef2ead1a10a717703bc436de7f353da76d6340e4587719b42b1693707964",
    "onnx/model.onnx": "59fd8dd78926e15907ab419303179e4196bdedd710e888773e2f0143fe430897",
}
MAP = {"contradiction": "CONTRADICTED", "entailment": "SUPPORTED", "neutral": "INSUFFICIENT"}


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def model_files(root, fetch):
    if fetch:
        root.mkdir(parents=True, exist_ok=True)
    for relpath, checksum in FILES.items():
        path = root / Path(relpath).name
        if fetch and not path.exists():
            tmp = path.with_suffix(path.suffix + ".part")
            try:
                with urlopen(f"https://huggingface.co/{MODEL}/resolve/{REV}/{relpath}", timeout=240) as src:
                    with tmp.open("wb") as dst:
                        shutil.copyfileobj(src, dst)
                if sha(tmp) != checksum:
                    raise ValueError(f"Unexpected checksum for {relpath}")
                tmp.replace(path)
            finally:
                tmp.unlink(missing_ok=True)
        if sha(path) != checksum:
            raise ValueError(f"Unexpected checksum for {relpath}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("inputs", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--model-dir", default=Path("model"), type=Path)
    p.add_argument("--fetch", action="store_true")
    args = p.parse_args()
    manifest = Path(str(args.output) + ".manifest.json")
    if args.output.exists() or manifest.exists():
        raise FileExistsError("Use a new output path")
    model_files(args.model_dir, args.fetch)
    config = json.loads((args.model_dir / "config.json").read_text(encoding="utf8"))
    labels = [config["id2label"][str(i)] for i in range(3)]
    if labels != list(MAP):
        raise ValueError(f"Unexpected label order {labels}")
    tok = tokenizers.Tokenizer.from_file(str(args.model_dir / "tokenizer.json")).compile()
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = opts.inter_op_num_threads = 1
    opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    opts.use_deterministic_compute = True
    session = ort.InferenceSession(str(args.model_dir / "model.onnx"), sess_options=opts,
                                    providers=["CPUExecutionProvider"])
    inputs = [item.name for item in session.get_inputs()]
    out, seen = [], set()
    for line in args.inputs.read_text(encoding="utf8").splitlines():
        item = json.loads(line)
        if not all(isinstance(item[k], str) and item[k].strip() for k in ("id", "evidence", "query")):
            raise ValueError("Non-empty string id, evidence and query required")
        identity = item["id"]
        if identity in seen:
            raise ValueError(f"Duplicate ID {identity}")
        seen.add(identity)
        pair = item["evidence"], item["query"]
        enc = tok.encode(pair, add_special_tokens=True, padding=None, truncation=None)
        size = len(enc.ids)
        if size > config["max_position_embeddings"]:
            raise ValueError(f"{identity} exceeds context limit ({size} tokens)")
        data = {"input_ids": enc.ids, "attention_mask": enc.attention_mask, "token_type_ids": enc.type_ids}
        feed = {k: np.asarray([data[k]], dtype=np.int64) for k in inputs}
        scores = session.run(["logits"], feed)[0][0]
        if scores.shape != (3,) or not np.isfinite(scores).all():
            raise ValueError(f"Invalid output for {identity}")
        label = labels[int(np.argmax(scores))]
        out.append({"id": identity, "tokens": size, "logits": dict(zip(labels, scores.tolist())),
                    "nli_label": label, "verdict": MAP[label]})
    if not out:
        raise ValueError("Empty input")
    with args.output.open("x", encoding="utf8") as stream:
        for x in out:
            print(json.dumps(x, ensure_ascii=False), file=stream)
    metadata = {
        "model": MODEL, "revision": REV, "files_sha256": FILES,
        "python": platform.python_version(), "numpy": np.__version__,
        "onnxruntime": ort.__version__, "tokenizers": tokenizers.__version__,
        "execution": "CPUExecutionProvider, sequential, 1 intra-op thread and 1 inter-op thread, deterministic compute",
        "inputs": inputs, "order": ["evidence", "query"], "batch_size": 1,
        "input_sha256": sha(args.inputs), "script_sha256": sha(Path(__file__)),
        "output_sha256": sha(args.output), "n": len(out), "labels_in_logit_order": labels,
        "map": MAP, "decision": "argmax, first maximum", "truncated": 0,
    }
    with manifest.open("x", encoding="utf8") as stream:
        print(json.dumps(metadata, indent=2), file=stream)
    print(f"{len(out)} pairs, max length {max(x['tokens'] for x in out)} tokens, {manifest}")


if __name__ == "__main__":
    main()
