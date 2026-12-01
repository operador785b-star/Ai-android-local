"""Evalúa la base, el mejor adaptador por validación y el último adaptador."""
import argparse
import json
import sys
from pathlib import Path

import torch
import transformers
from peft import PeftModel

from datos import HERE, SUITES, audit, rows
from estado import selected_checkpoints
from precision import PRECISIONS, configure_cuda_math, cuda_dtype

sys.path.insert(0,str(HERE.parent))
from evaluar import MODEL, REV, SHA, SYSTEM, base_path, digest, infer, load_base, save, stop_ids


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("piloto",type=Path,help="La carpeta de entrenar.py que contiene final.json")
    cli.add_argument("output",type=Path)
    args=cli.parse_args()
    torch.set_num_threads(2)
    audit()
    experiment, selected=selected_checkpoints(args.piloto)
    if (experiment["model"],experiment["revision"],experiment["base_sha256"])!=(MODEL,REV,SHA):
        raise ValueError("Checkpoint de una base diferente")
    dtype_name=experiment["dtype"]
    modes={str(dtype).removeprefix("torch."):name for name,dtype in PRECISIONS.items()}
    if dtype_name not in modes:
        cli.error(f"Precisión del checkpoint desconocida: {dtype_name}")
    try:
        dtype=cuda_dtype(modes[dtype_name])
    except RuntimeError as error:
        cli.error(str(error))
    configure_cuda_math(dtype)
    args.output.mkdir(parents=True,exist_ok=True)
    selection=dict(experimento=experiment,checkpoint=selected,
                   bancos={label:digest(path) for label,path in SUITES.items()})
    plan=args.output/"seleccion.json"
    if plan.exists() and json.loads(plan.read_text())!=selection:
        raise ValueError("Esta evaluación ya tiene una selección distinta de checkpoints")
    save(plan,selection)
    device="cuda:0"
    network,tokenizer=load_base(base_path(),device,dtype)
    eos,pad=stop_ids(network,tokenizer)
    meta=dict(model=MODEL,revision=REV,weights_sha256=SHA,dtype=dtype_name,sampling="greedy",
              system=SYSTEM,enable_thinking=False,use_cache=True,eos=eos,pad=pad,
              transformers=transformers.__version__,torch=str(torch.__version__),
              device=device,gpu=torch.cuda.get_device_name(0))
    for label,suite in SUITES.items():
        print(f"Evaluando original · {label}",flush=True)
        infer(network,tokenizer,rows(suite),eos,pad,device,args.output/f"{label}-original.json",
              dict(**meta,suite=selection["bancos"][label],adapter_sha256=None))
    same_checkpoint=selected["mejor"]["checkpoint"]==selected["ultimo"]["checkpoint"]
    network=PeftModel.from_pretrained(network,args.piloto/selected["mejor"]["checkpoint"],adapter_name="mejor")
    for name,item in selected.items():
        if name=="ultimo" and not same_checkpoint:
            network.load_adapter(args.piloto/item["checkpoint"],adapter_name=name)
            network.set_adapter(name)
        for label,suite in SUITES.items():
            out=args.output/f"{label}-{name}.json"
            if name=="ultimo" and same_checkpoint:
                reused=json.loads((args.output/f"{label}-mejor.json").read_text())
                if out.exists() and json.loads(out.read_text())!=reused:
                    raise ValueError("Informe final existente difiere del mismo adaptador")
                save(out,reused)
                continue
            print(f"Evaluando {name} · {label}",flush=True)
            infer(network,tokenizer,rows(suite),eos,pad,device,out,
                  dict(**meta,suite=selection["bancos"][label],adapter_sha256=item["adapter_sha256"]))


if __name__=="__main__":
    main()
