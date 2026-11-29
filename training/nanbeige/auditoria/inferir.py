"""Inferencia pareada del Nanbeige oficial y su adaptador archivado."""
import argparse
import json
import resource
import sys
import time
from pathlib import Path

import torch
import transformers
from peft import PeftModel, __version__ as peft_version

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent))
from modelo import REV, SYSTEM, chat, digest, loader, model, prompt, snapshot
from piloto import save


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("adapter", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--suite", type=Path, default=D / "casos.jsonl")
    parser.add_argument("--parte", type=int, default=0)
    parser.add_argument("--partes", type=int, default=1)
    args = parser.parse_args()
    if not 0 <= args.parte < args.partes:
        parser.error("Parte fuera de rango")
    args.output.mkdir(parents=True, exist_ok=True)
    archive = args.adapter / "adapter_model.safetensors"
    if digest(archive) != "495bc04d4646cb88987c7edc2c51a747c650d426e859b2123923ea7603a3896a":
        raise ValueError("El adaptador no coincide con el piloto evaluado")
    torch.set_num_threads(4)
    path = snapshot(True)
    _, tok = loader(path)
    network = model(path, "cpu")
    suite = args.suite
    cases = [json.loads(line) for line in suite.read_text().splitlines()][args.parte::args.partes]
    metadata = dict(revision=REV, suite=digest(suite), system=SYSTEM, backend="transformers",
                    transformers=transformers.__version__, torch=str(torch.__version__), peft=peft_version,
                    dtype="bfloat16", parte=args.parte, partes=args.partes, threads=4, device="cpu", sampling="greedy", use_cache=True,
                    enable_thinking=False, preserve_thinking=False, eos=tok.eos_token_id, pad=tok.pad_token_id)
    for name in ("original", "piloto"):
        if name == "piloto":
            network = PeftModel.from_pretrained(network, args.adapter)
        network.eval()
        records = []
        with torch.inference_mode():
            for case in cases:
                inputs = tok(prompt(tok, chat(case["prompt"])), add_special_tokens=False, return_tensors="pt")
                start = time.monotonic()
                config = transformers.GenerationConfig(do_sample=False, use_cache=True,
                    eos_token_id=tok.eos_token_id, pad_token_id=tok.pad_token_id, max_new_tokens=case["max_tokens"])
                generated = network.generate(**inputs, generation_config=config)
                tokens = generated[0, inputs.input_ids.shape[1]:].tolist()
                records.append(dict(id=case["id"], tokens=len(tokens), prompt_tokens=inputs.input_ids.shape[1],
                    limit=case["max_tokens"], eos=bool(tokens and tokens[-1]==tok.eos_token_id),
                    seconds=time.monotonic()-start, answer=tok.decode(tokens, skip_special_tokens=True)))
                save(args.output / (name + ".json"), dict(**metadata, cases=records,
                    adapter_sha256=digest(archive) if name=="piloto" else None,
                    peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
                print(name, case["id"], records[-1]["tokens"], records[-1]["eos"], flush=True)


if __name__ == "__main__":
    main()
