"""Continúa el mismo adaptador PEFT con dos intervenciones predefinidas."""
import argparse
import hashlib
import json
import math
import random
import re
import sys
from pathlib import Path

import torch
from peft import PeftModel

DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(DIR.parent))
from base import MODEL, REV, load, save_adapter, snapshot
from corpus import HERE, ROOT, digest, encode, key, rows, splits
from smoke import loss_on, validation

REF = "58947c723243ce14086e6a457a7b8c5bed232215d8ec60618cf185cd1c277865"
REF_CONFIG = "7d3d507a3e42f30f0bf5b31d7c6b1fd11ce4d87b89dd5ec1f1ec4040ae1bf237"
CONFIGS = {"A": (3e-5, 4), "B": (6e-5, 2)}


def corpus():
    previous = splits()
    train = previous["train"] + rows(DIR / "datos.jsonl")
    held = previous["validation"] + rows(HERE / "holdout.jsonl") + rows(HERE / "transferencia-es.jsonl") + rows(DIR / "nuevas.jsonl")
    for path in (ROOT / "evaluation").glob("*.jsonl"):
        held.extend(row for row in rows(path) if "prompt" in row)
    prompts = [key(row["prompt"]) for row in train]
    if len(set(prompts)) != len(prompts) or set(prompts) & {key(row["prompt"]) for row in held}:
        raise ValueError("Pregunta duplicada o reservada")
    if {row["family"] for row in train} & {row.get("family") for row in held}:
        raise ValueError("Familia reservada")
    return train, previous["validation"]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("variant", choices=CONFIGS)
    cli.add_argument("reference", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--base-local", type=Path)
    args = cli.parse_args()
    train, valid = corpus()
    lr, group_size = CONFIGS[args.variant]
    train_adapter(args, train, valid, lr, group_size,
                  lambda layer, name: layer >= 18 if args.variant == "A" else ".w2." in name,
                  (DIR / "datos.jsonl", HERE / "examples.jsonl"))


def train_adapter(args, train, valid, lr, group_size, select, data_files):
    ref = args.reference
    if digest(ref / "adapter_model.safetensors") != REF or digest(ref / "adapter_config.json") != REF_CONFIG:
        raise ValueError("Se necesita el paso 6 original del experimento")
    args.output.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(2)
    torch.manual_seed(42)
    random.Random(42).shuffle(train)
    base, tok = load(snapshot(args.base_local), torch.bfloat16, "cpu")
    model = PeftModel.from_pretrained(base, ref, is_trainable=True)
    selected = []
    for name, parameter in model.named_parameters():
        if parameter.requires_grad:
            match = re.search(r"\.layers\.(\d+)\.", name)
            if not match or ".lora_" not in name:
                raise ValueError(name)
            keep = select(int(match[1]), name)
            parameter.requires_grad_(keep)
            if keep:
                selected.append(name)
    params = [p for p in model.parameters() if p.requires_grad]
    if not params:
        raise RuntimeError("Selección de tensores vacía")
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    valid = [encode(row, tok, 256) for row in valid]
    samples = [encode(row, tok, 256) for row in train]
    initial = validation(model, valid, "cpu")
    optimizer = torch.optim.AdamW(params, lr=lr)
    log = []
    model.train()
    for start in range(0, len(samples), group_size):
        group = samples[start:start + group_size]
        optimizer.zero_grad(set_to_none=True)
        losses = []
        for sample in group:
            loss = loss_on(model, sample, "cpu")
            losses.append(loss.item())
            (loss / len(group)).backward()
        grad = torch.nn.utils.clip_grad_norm_(params, 1.0, error_if_nonfinite=True).item()
        if grad <= 0 or not all(map(math.isfinite, losses)):
            raise RuntimeError("Gradientes o pérdida inválidos")
        optimizer.step()
        step = {"step": len(log) + 1, "losses": losses, "grad_norm": grad}
        log.append(step)
        print(step, flush=True)
    final = validation(model, valid, "cpu")
    save_adapter(model, args.output)
    sha = digest(args.output / "adapter_model.safetensors")
    if sha == REF:
        raise RuntimeError("Los pesos del adaptador no cambiaron")
    report = {"variant": args.variant, "reference": REF, "base": MODEL, "revision": REV,
              "adapter_sha256": sha, "device": "cpu", "threads": 2, "base_dtype": "bfloat16",
              "torch": str(torch.__version__), "seed": 42, "lr": lr, "accumulation": group_size,
              "trainable_parameters": sum(p.numel() for p in params), "updated_tensors": selected,
              "data_sha256": {p.name: digest(p) for p in data_files},
              "prompt_order_sha256": [hashlib.sha256(r["prompt"].encode()).hexdigest() for r in train],
              "validation_before": initial, "validation_after": final, "steps": log}
    (args.output / "training.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
