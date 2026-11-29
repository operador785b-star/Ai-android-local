"""SFT sobre la respuesta, con base BF16 y LoRA en dos proyecciones de la última capa."""
import argparse
import json
import math
import os
import resource
import sys
import time
from pathlib import Path

import torch
from modelo import HERE, REPO, REV, chat, digest, loader, model, prompt, snapshot

LFM = HERE.parent / "lfm3"
sys.path.insert(0, str(LFM))
from corpus import key, rows, splits

TRAIN = LFM / "fase3/foco.jsonl"
REPLAY = LFM / "examples.jsonl"
RESERVED = HERE / "reserva.jsonl"


def datasets():
    old = splits()
    # Seven numerical and five coding examples, plus explicit capability replay.
    train = rows(TRAIN) + [old["train"][i] for i in (8, 9, 11, 15, 19)]
    train_prompts = {key(x["prompt"]) for x in train}
    reserved = [*rows(RESERVED), *old["validation"]]
    if len(train_prompts) != len(train) or train_prompts & {key(x["prompt"]) for x in reserved}:
        raise ValueError("Particiones solapadas")
    return train, old["validation"]


def encoded(tok, row, device):
    messages = chat(row["prompt"])
    prefix = prompt(tok, messages)
    full = prompt(tok, messages + [{"role": "assistant", "content": row["answer"]}], False)
    if not full.startswith(prefix) or not full.endswith(tok.eos_token + "\n"):
        raise ValueError("Frontera del turno distinta")
    prefix_ids = tok.encode(prefix, add_special_tokens=False)
    ids = tok.encode(full[:-1], add_special_tokens=False)
    if ids[:len(prefix_ids)] != prefix_ids or len(ids) > 192 or ids[-1] != tok.eos_token_id:
        raise ValueError("Secuencia de entrenamiento no válida")
    return torch.tensor([ids],device=device), torch.tensor([[-100]*len(prefix_ids)+ids[len(prefix_ids):]],device=device)


def evaluate(network, tok, device, output, suite=RESERVED):
    from transformers import GenerationConfig
    start = time.monotonic()
    data = []
    network.eval()
    with torch.inference_mode():
        for case in rows(suite):
            inputs = tok(prompt(tok, chat(case["prompt"])), add_special_tokens=False, return_tensors="pt").to(device)
            begin = time.monotonic()
            result = network.generate(**inputs, generation_config=GenerationConfig(
                do_sample=False, use_cache=True, eos_token_id=tok.eos_token_id, pad_token_id=tok.pad_token_id,
                max_new_tokens=case["max_tokens"]))
            taken = result[0,inputs.input_ids.shape[1]:].tolist()
            record = dict(id=case["id"], answer=tok.decode(taken,skip_special_tokens=True), tokens=len(taken),
                          eos=bool(taken and taken[-1]==tok.eos_token_id), seconds=time.monotonic()-begin)
            data.append(record)
            save(output, dict(revision=REV, suite=digest(suite), cases=data, device=device, total_s=time.monotonic()-start,
                              peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
            print(case["id"], record["tokens"], flush=True)


def save(path, obj):
    stage = path.with_suffix(".tmp")
    stage.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n")
    os.replace(stage,path)


def sft(network, tok, device, out):
    from peft import LoraConfig, get_peft_model
    import random
    cfg = LoraConfig(task_type="CAUSAL_LM",r=4,lora_alpha=8,lora_dropout=0.0,bias="none",
                     target_modules=["q_proj","down_proj"], layers_to_transform=[21], revision=REV)
    network = get_peft_model(network,cfg)
    network.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant":False})
    params = [v for v in network.parameters() if v.requires_grad]
    names = [k for k,v in network.named_parameters() if v.requires_grad]
    if len(params)!=4 or any(".layers.21." not in name or ".lora_" not in name for name in names):
        raise ValueError(names)
    train, validation = datasets()
    random.Random(42).shuffle(train)
    def loss(row):
        ids, labels = encoded(tok,row,device)
        return network(input_ids=ids,labels=labels,use_cache=False).loss
    def val():
        network.eval()
        with torch.no_grad():
            return sum(loss(row).item() for row in validation)/len(validation)
    before = val()
    network.train()
    optimizer = torch.optim.AdamW(params,lr=1e-4)
    steps=[]
    for i in range(0,len(train),4):
        group=train[i:i+4]
        optimizer.zero_grad(set_to_none=True)
        losses=[]
        for row in group:
            value=loss(row)
            losses.append(value.item())
            (value/len(group)).backward()
        grad=torch.nn.utils.clip_grad_norm_(params,1.0,error_if_nonfinite=True).item()
        if not math.isfinite(sum(losses)) or grad<=0:
            raise ValueError("Pérdida o gradiente inválido")
        optimizer.step()
        steps.append({"losses":losses,"grad_norm":grad})
        print(steps[-1],flush=True)
    after=val()
    adapter=out/"adapter"
    network.peft_config["default"].base_model_name_or_path=REPO
    network.save_pretrained(adapter,safe_serialization=True,save_embedding_layers=False)
    # Persist the optimizer so this exact checkpoint can be resumed.
    torch.save(optimizer.state_dict(),adapter/"optimizer.pt")
    info=dict(base=REPO,revision=REV,dtype="bf16",device=device,seed=42,lr=1e-4,rank=4,accumulation=4,
              validation_before=before,validation_after=after,steps=steps,modules=names,torch=str(torch.__version__),
              prompt_order=[r["family"]+":"+r["prompt"] for r in train],data_sha256=[digest(TRAIN),digest(REPLAY)],
              adapter_sha256=digest(adapter/"adapter_model.safetensors"))
    save(out/"training.json",info)
    return network.unload()


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("phase",choices=["baseline","pilot","control"])
    cli.add_argument("out",type=Path)
    cli.add_argument("--device",choices=["cpu","cuda"],default="cpu")
    cli.add_argument("--adapter",type=Path)
    args=cli.parse_args()
    if (args.phase=="control") != (args.adapter is not None):
        cli.error("--adapter se requiere exclusivamente para control")
    torch.set_num_threads(2)
    torch.manual_seed(42)
    args.out.mkdir(parents=True,exist_ok=True)
    path=snapshot(True)
    _,tok=loader(path)
    network=model(path,args.device)
    if args.phase=="control":
        from peft import PeftModel
        suite=HERE/"control.jsonl"
        record=json.loads((args.adapter/"training.json").read_text())
        if (record["revision"],record["adapter_sha256"]) != (REV,digest(args.adapter/"adapter_model.safetensors")):
            raise ValueError("Checkpoint de control distinto")
        evaluate(network,tok,args.device,args.out/"baseline.json",suite)
        tuned=PeftModel.from_pretrained(network,args.adapter)
        evaluate(tuned,tok,args.device,args.out/"pilot.json",suite)
        return
    if args.phase=="pilot":
        from peft import PeftModel
        network=sft(network,tok,args.device,args.out)
        network=PeftModel.from_pretrained(network,args.out/"adapter")
    evaluate(network,tok,args.device,args.out/(args.phase+".json"))


if __name__=="__main__":
    main()
