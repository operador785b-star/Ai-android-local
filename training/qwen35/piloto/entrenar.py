"""Un único piloto SFT con LoRA sobre el Qwen oficial. El diagnóstico sintético va aparte."""
import argparse
import hashlib
import json
import math
import os
import random
import re
import sys
import tempfile
from pathlib import Path

import torch
from peft import LoraConfig, PeftModel, get_peft_model

from datos import HERE, REPLAY, EXTRA, sets, encode

sys.path.insert(0,str(HERE.parent))
from evaluar import MODEL, REV, SHA, SYSTEM, base_path, digest, load_base, save


def targets(network, config):
    count=network.config.text_config.num_hidden_layers
    first=count-min(config["last_layers"],count)
    suffixes=set(config["targets"])
    matches={}
    for name,module in network.named_modules():
        match=re.fullmatch(r"model\.language_model\.layers\.(\d+)\.(.+)",name)
        if match and int(match[1])>=first and match[2] in suffixes:
            if not isinstance(module,torch.nn.Linear):
                raise ValueError(f"Proyección no lineal: {name}")
            matches[name]=match[2]
    expected=(count-first)*2  # MLP y una proyección de salida de atención por capa.
    if len(matches)!=expected or set(matches.values())!=suffixes:
        raise ValueError(f"Configuración de capas inesperada: {matches}")
    return sorted(matches)


def wrap(network, config, names, resume=None):
    if resume is None:
        lora=LoraConfig(task_type="CAUSAL_LM",r=config["rank"],lora_alpha=config["alpha"],
                        lora_dropout=0.0,bias="none",target_modules=names,revision=REV)
        model=get_peft_model(network,lora)
    else:
        model=PeftModel.from_pretrained(network,resume,is_trainable=True)
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant":False})
    named={n:p for n,p in model.named_parameters() if p.requires_grad}
    if len(named)!=2*len(names) or any(
        not any(n.startswith(f"base_model.model.{target}.lora_") for target in names) for n in named
    ):
        raise ValueError(f"Tensores entrenables inesperados: {list(named)}")
    return model, named


def loss_on(network, tokens, device):
    ids, labels=tokens
    x=torch.tensor([ids],device=device)
    y=torch.tensor([labels],device=device)
    return network(input_ids=x,labels=y,use_cache=False).loss


def evaluate_loss(network, batches, device):
    network.eval()
    total=0.0
    count=0
    with torch.no_grad():
        for batch in batches:
            supervised=sum(v!=-100 for v in batch[1])
            value=loss_on(network,batch,device).item()
            if not math.isfinite(value):
                raise RuntimeError("Pérdida de validación no finita")
            total+=value*supervised
            count+=supervised
    return total/count


def forward_backward(network, optimizer, items, parameters, device, preflight=False):
    network.train()
    optimizer.zero_grad(set_to_none=True)
    losses=[]
    strength=sum(sum(x!=-100 for x in labels) for _,labels in items)
    for batch in items:
        score=loss_on(network,batch,device)
        value=score.item()
        if not math.isfinite(value):
            raise RuntimeError("Pérdida no finita")
        supervised=sum(x!=-100 for x in batch[1])
        (score*(supervised/strength)).backward()
        losses.append((value,supervised))
    if preflight and any(v.grad is None for v in parameters):
        raise RuntimeError("Alguna proyección LoRA no recibió gradiente")
    norm=torch.nn.utils.clip_grad_norm_(parameters,1.0,error_if_nonfinite=True).item()
    if norm<=0:
        raise RuntimeError("Gradiente nulo")
    if preflight:
        optimizer.zero_grad(set_to_none=True)
    else:
        optimizer.step()
    return sum(val*size for val,size in losses)/strength,norm


def checkpoint(out, network, optimizer, state):
    folder=out/f"paso-{state['paso']:03d}"
    if folder.exists():
        raise FileExistsError(folder)
    with tempfile.TemporaryDirectory(dir=out) as scratch:
        dest=Path(scratch)/"checkpoint"
        network.peft_config["default"].base_model_name_or_path=MODEL
        network.save_pretrained(dest,safe_serialization=True,save_embedding_layers=False)
        torch.save(dict(optimizer=optimizer.state_dict(),cpu_random=torch.get_rng_state(),
                        cuda_random=torch.cuda.get_rng_state_all()),dest/"estado.pt")
        state.update(adapter_sha256=digest(dest/"adapter_model.safetensors"),
                     optimizer_sha256=digest(dest/"estado.pt"))
        save(dest/"metricas.json",state)
        os.replace(dest,folder)
    return folder


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--reanudar",action="store_true")
    args=parser.parse_args()
    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported(including_emulation=False):
        parser.error("El piloto requiere CUDA con BF16 nativo. Utiliza una GPU compatible en el cuaderno.")
    device="cuda:0"
    config=json.loads((HERE/"config.json").read_text())
    out=args.output
    out.mkdir(parents=True,exist_ok=True)
    previous=sorted(out.glob("paso-*"))
    if bool(previous)!=args.reanudar or (out/"final.json").exists():
        parser.error("Usa una carpeta nueva o reanuda un piloto interrumpido")
    torch.manual_seed(config["seed"])
    torch.cuda.manual_seed_all(config["seed"])
    torch.set_num_threads(2)
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.benchmark=False
    dataset=sets()
    random.Random(config["seed"]).shuffle(dataset["train"])
    identity=dict(model=MODEL,revision=REV,base_sha256=SHA,config=config,
                  data={p.name:digest(p) for p in (REPLAY,EXTRA)},dtype="bfloat16",
                  torch=str(torch.__version__),gpu=torch.cuda.get_device_name(0),
                  train_ids_sha256=hashlib.sha256("\n".join(r["id"] for r in dataset["train"]).encode()).hexdigest())
    restore=previous[-1] if previous else None
    state=json.loads((restore/"metricas.json").read_text()) if restore else None
    if state and (identity!=state["experiment"] or
       digest(restore/"adapter_model.safetensors")!=state["adapter_sha256"] or
       digest(restore/"estado.pt")!=state["optimizer_sha256"]):
        raise ValueError("Estado de reanudación incompatible")
    base,tokenizer=load_base(base_path(),device)
    max_tokens=config["sequence_limit"]
    batches={split:[encode(tokenizer,SYSTEM,r,max_tokens) for r in rows] for split,rows in dataset.items()}
    names=targets(base,config)
    network,named=wrap(base,config,names,restore)
    parameters=list(named.values())
    optimizer=torch.optim.AdamW(parameters,lr=config["lr"])
    group=config["group_size"]
    train=batches["train"]
    groups=[train[i:i+group] for i in range(0,len(train),group)]
    limit=min(len(groups),config["max_steps"])
    if state:
        payload=torch.load(restore/"estado.pt",map_location="cpu",weights_only=True)
        optimizer.load_state_dict(payload["optimizer"])
        torch.set_rng_state(payload["cpu_random"])
        torch.cuda.set_rng_state_all(payload["cuda_random"])
        restored=evaluate_loss(network,batches["validation"],device)
        if not math.isclose(restored,state["validacion"],rel_tol=1e-4,abs_tol=1e-4):
            raise ValueError("La pérdida restaurada difiere")
    else:
        value,norm=forward_backward(network,optimizer,train[:1],parameters,device,preflight=True)
        baseline=evaluate_loss(network,batches["validation"],device)
        state=dict(experiment=identity,paso=0,validacion_original=baseline,mejor_paso=None,mejor_perdida=None,
                   sin_mejora=0,train_steps=[],validaciones=[],gradiente_previo=norm,perdida_previa=value,
                   proyecciones=names,parametros=sum(p.numel() for p in parameters))
        print(json.dumps({k:state[k] for k in ("gradiente_previo","perdida_previa","validacion_original","parametros")}),flush=True)
    for i in range(state["paso"],limit):
        if state["sin_mejora"]>=config["patience"]:
            break
        value,norm=forward_backward(network,optimizer,groups[i],parameters,device)
        step=i+1
        state["train_steps"].append(dict(paso=step,perdida=value,gradiente=norm))
        print(json.dumps(state["train_steps"][-1]),flush=True)
        if step%config["verify_every"]!=0 and step!=limit:
            continue
        current=evaluate_loss(network,batches["validation"],device)
        state["validacion"]=current
        state["paso"]=step
        state["validaciones"].append(dict(paso=step,perdida=current))
        best=state["mejor_perdida"]
        if best is None or current<best-config["min_delta"]:
            state.update(mejor_paso=step,mejor_perdida=current,sin_mejora=0)
        else:
            state["sin_mejora"]+=1
        checkpoint(out,network,optimizer,state)
    best_dir=out/f"paso-{state['mejor_paso']:03d}"
    save(out/"final.json",dict(mejor_checkpoint=best_dir.name,paso_final=state["paso"],
         validation_original=state["validacion_original"],validation_checkpoint=state["mejor_perdida"],
         detenido_temprano=state["paso"]<limit,
         pico_cuda_reservado_bytes=torch.cuda.max_memory_reserved()))
    print((out/"final.json").read_text(),flush=True)


if __name__=="__main__":
    main()
