"""Inferencia BF16 del Qwen oficial sobre el mismo banco que Nanbeige."""
import argparse
import json
import platform
import resource
import sys
import time
from pathlib import Path

import torch
import transformers
from huggingface_hub import snapshot_download
from transformers import AutoModelForImageTextToText, AutoTokenizer, GenerationConfig

HERE = Path(__file__).resolve().parent
NAN = HERE.parent / "nanbeige"
sys.path.insert(0, str(NAN))
from modelo import SYSTEM, chat, digest
from piloto import save

MODEL = "Qwen/Qwen3.5-2B"
REV = "15852e8c16360a2fea060d615a32b45270f8a8fc"
WEIGHTS = "model.safetensors-00001-of-00001.safetensors"
SHA = "aa33250c4fc64891ddfaba3a314fd9542ea371843c387178b425fbcc5ed680b1"
SUITE = NAN / "definitiva/casos.jsonl"


def base_path():
    path=Path(snapshot_download(MODEL,revision=REV,allow_patterns=[
        WEIGHTS,"model.safetensors.index.json","config.json","tokenizer*","chat_template.jinja","merges.txt","vocab.json"]))
    if digest(path/WEIGHTS)!=SHA:
        raise ValueError("Huella distinta a la publicada por el repositorio del modelo")
    return path


def load_base(path,device,dtype=torch.bfloat16):
    tokenizer=AutoTokenizer.from_pretrained(path,local_files_only=True)
    network,loading=AutoModelForImageTextToText.from_pretrained(path,local_files_only=True,dtype=dtype,
        device_map={"":device},attn_implementation="eager",use_safetensors=True,output_loading_info=True)
    if any(loading.get(k) for k in ("missing_keys","unexpected_keys","mismatched_keys","error_msgs")):
        raise ValueError(loading)
    network.eval()
    return network,tokenizer


def stop_ids(network,tokenizer):
    # El chat termina en im_end, mientras el checkpoint declara endoftext.
    chat_end=tokenizer.eos_token_id
    model_end=network.config.text_config.eos_token_id
    if tokenizer.convert_ids_to_tokens([chat_end,model_end]) != ["<|im_end|>","<|endoftext|>"]:
        raise ValueError((chat_end,model_end))
    eos=[chat_end,model_end]
    pad=tokenizer.pad_token_id
    return eos,pad


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output",type=Path)
    cli.add_argument("--parte",type=int,default=0)
    cli.add_argument("--partes",type=int,default=1)
    args=cli.parse_args()
    if not 0 <= args.parte < args.partes:
        cli.error("Parte fuera de rango")
    torch.set_num_threads(4)
    out=args.output
    out.parent.mkdir(parents=True,exist_ok=True)
    cases=[json.loads(line) for line in SUITE.read_text().splitlines()][args.parte::args.partes]
    network,tokenizer=load_base(base_path(),"cpu")
    eos,pad=stop_ids(network,tokenizer)
    cpu=next((l.split(":",1)[1].strip() for l in Path("/proc/cpuinfo").read_text().splitlines()
              if l.startswith("model name")),platform.processor())
    meta=dict(model=MODEL,revision=REV,weights_sha256=SHA,suite=digest(SUITE),system=SYSTEM,
        backend="transformers",transformers=transformers.__version__,torch=str(torch.__version__),
        dtype="bfloat16",parte=args.parte,partes=args.partes,threads=4,device="cpu",sampling="greedy",
        use_cache=True,enable_thinking=False,preserve_thinking=False,eos=eos,pad=pad,
        cpu=cpu,architecture=platform.machine())
    infer(network,tokenizer,cases,eos,pad,"cpu",out,meta)


def infer(network,tokenizer,cases,eos,pad,device,out,meta):
    rows=[]
    peak_rss=0
    if out.exists():
        prior=json.loads(out.read_text())
        rows=prior.pop("cases")
        peak_rss=prior.pop("peak_rss_kib")
        if prior!=meta or [(r["id"],r["limit"]) for r in rows]!=[
            (case["id"],case["max_tokens"]) for case in cases[:len(rows)]
        ]:
            raise ValueError(f"Informe parcial incompatible: {out}")
    network.eval()
    with torch.inference_mode():
        for case in cases[len(rows):]:
            rendered=tokenizer.apply_chat_template(chat(case["prompt"]),tokenize=False,
                                                   add_generation_prompt=True,enable_thinking=False)
            if not rendered.rstrip().endswith("<think>\n\n</think>"):
                raise ValueError("La plantilla no cerró el bloque de pensamiento")
            inputs=tokenizer(rendered,add_special_tokens=False,return_tensors="pt").to(device)
            if str(device).startswith("cuda"):
                torch.cuda.synchronize()
            start=time.monotonic()
            config=GenerationConfig(do_sample=False,use_cache=True,eos_token_id=eos,pad_token_id=pad,
                                    max_new_tokens=case["max_tokens"])
            result=network.generate(**inputs,generation_config=config)
            tokens=result[0,inputs.input_ids.shape[1]:].tolist()
            if str(device).startswith("cuda"):
                torch.cuda.synchronize()
            rows.append(dict(id=case["id"],tokens=len(tokens),prompt_tokens=inputs.input_ids.shape[1],
                limit=case["max_tokens"],eos=bool(tokens and tokens[-1] in eos),
                seconds=time.monotonic()-start,answer=tokenizer.decode(tokens,skip_special_tokens=True)))
            peak_rss=max(peak_rss,resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
            save(out,dict(**meta,cases=rows,peak_rss_kib=peak_rss))
            print(case["id"],len(tokens),rows[-1]["eos"],flush=True)


if __name__=="__main__":
    main()
