"""Evalúa en el mismo proceso la base y el mejor adaptador. Solo hace inferencia."""
import argparse
import json
import sys
from pathlib import Path

import torch
import transformers
from peft import PeftModel

from datos import HERE, NEW, ARCHIVE, rows

sys.path.insert(0,str(HERE.parent))
from evaluar import MODEL, REV, SHA, SYSTEM, base_path, digest, infer, load_base, stop_ids


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("piloto",type=Path,help="La carpeta de entrenar.py que contiene final.json")
    cli.add_argument("output",type=Path)
    args=cli.parse_args()
    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported(including_emulation=False):
        cli.error("La prueba pareada usa CUDA BF16 para los dos modelos")
    torch.set_num_threads(2)
    torch.backends.cuda.matmul.allow_tf32=False
    files={"historico":ARCHIVE,"nuevo":NEW}
    final=json.loads((args.piloto/"final.json").read_text())
    checkpoint=args.piloto/final["mejor_checkpoint"]
    state=json.loads((checkpoint/"metricas.json").read_text())
    if (state["experiment"]["revision"],state["experiment"]["base_sha256"])!=(REV,SHA):
        raise ValueError("Checkpoint de una base diferente")
    sha=digest(checkpoint/"adapter_model.safetensors")
    if sha!=state["adapter_sha256"]:
        raise ValueError("Checkpoint incompleto")
    args.output.mkdir(parents=True,exist_ok=True)
    device="cuda:0"
    network,tokenizer=load_base(base_path(),device)
    eos,pad=stop_ids(network,tokenizer)
    meta=dict(model=MODEL,revision=REV,weights_sha256=SHA,dtype="bfloat16",sampling="greedy",
              system=SYSTEM,enable_thinking=False,use_cache=True,eos=eos,pad=pad,
              transformers=transformers.__version__,torch=str(torch.__version__),
              device=device,gpu=torch.cuda.get_device_name(0))
    for name in ("original","piloto"):
        if name=="piloto":
            network=PeftModel.from_pretrained(network,checkpoint)
        for label,suite in files.items():
            infer(network,tokenizer,rows(suite),eos,pad,device,args.output/f"{label}-{name}.json",
                  dict(**meta,suite=digest(suite),adapter_sha256=sha if name=="piloto" else None))


if __name__=="__main__":
    main()
