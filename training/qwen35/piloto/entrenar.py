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
from time import perf_counter

import torch
from peft import LoraConfig, PeftModel, get_peft_model

from datos import HERE, REPLAY, EXTRA, audit, encode
from estado import latest_valid
from precision import FP16_SEQUENCE_LIMIT, configure_cuda_math, cuda_dtype, make_scaler, memory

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
        model=get_peft_model(network,lora,autocast_adapter_dtype=True)
    else:
        model=PeftModel.from_pretrained(network,resume,is_trainable=True,autocast_adapter_dtype=True)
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


def forward_backward(network, optimizer, items, parameters, device, preflight=False, scaler=None):
    if scaler is not None and any(p.dtype != torch.float32 for p in parameters):
        raise RuntimeError("El perfil FP16 requiere parámetros LoRA entrenables en FP32")
    network.train()
    strength=sum(sum(x!=-100 for x in labels) for _,labels in items)
    for attempt in range(3 if scaler is not None else 1):
        optimizer.zero_grad(set_to_none=True)
        weighted_loss=0.0
        for batch in items:
            score=loss_on(network,batch,device)
            value=score.item()
            if not math.isfinite(value):
                raise RuntimeError("Pérdida NaN/Inf antes del escalado")
            supervised=sum(x!=-100 for x in batch[1])
            weight=supervised/strength
            loss=score*weight
            # Se evita autocast global para conservar los cálculos FP32 internos de DeltaNet.
            (scaler.scale(loss) if scaler is not None else loss).backward()
            weighted_loss+=value*weight
        if any(p.grad is None for p in parameters):
            raise RuntimeError("Alguna proyección LoRA no recibió gradiente")
        if scaler is not None:
            scaler.unscale_(optimizer)
        norm=torch.nn.utils.clip_grad_norm_(parameters,1.0).item()
        if not math.isfinite(norm):
            if scaler is not None:
                # Se descarta el grupo entero. No se actualiza AdamW con este gradiente.
                scaler.update(new_scale=scaler.get_scale()*0.5)
                print(f"Gradiente NaN/Inf (intento {attempt+1}/3). Nueva escala: {scaler.get_scale()}",
                      file=sys.stderr,flush=True)
                continue
            raise RuntimeError("Gradiente NaN/Inf")
        if norm<=0:
            raise RuntimeError("Gradiente nulo")
        if preflight:
            optimizer.zero_grad(set_to_none=True)
            if scaler is not None:
                scaler.update(new_scale=scaler.get_scale())
        elif scaler is not None:
            scaler.step(optimizer)
            scaler.update()
        else:
            optimizer.step()
        if not preflight and not torch.stack([torch.isfinite(p).all() for p in parameters]).all().item():
            raise RuntimeError("Parámetros LoRA NaN/Inf después de actualizar")
        return weighted_loss,norm
    raise RuntimeError("Gradientes NaN/Inf en tres intentos FP16. No se aplicó ninguna actualización.")


def checkpoint(out, network, optimizer, state, scaler=None):
    folder=out/f"paso-{state['paso']:03d}"
    if folder.exists():
        raise FileExistsError(folder)
    with tempfile.TemporaryDirectory(dir=out) as scratch:
        dest=Path(scratch)/"checkpoint"
        network.peft_config["default"].base_model_name_or_path=MODEL
        network.save_pretrained(dest,safe_serialization=True,save_embedding_layers=False)
        payload=dict(optimizer=optimizer.state_dict(),cpu_random=torch.get_rng_state(),
                     cuda_random=torch.cuda.get_rng_state_all())
        if scaler is not None:
            payload["scaler"]=scaler.state_dict()
        torch.save(payload,dest/"estado.pt")
        state.update(adapter_sha256=digest(dest/"adapter_model.safetensors"),
                     config_sha256=digest(dest/"adapter_config.json"),
                     optimizer_sha256=digest(dest/"estado.pt"))
        save(dest/"metricas.json",state)
        os.replace(dest,folder)
    return folder


def one_update(network, optimizer, parameters, group, device, scaler):
    before=evaluate_loss(network,group,device)
    initial=[p.detach().clone() for p in parameters]
    initial_scale=scaler.get_scale() if scaler is not None else None
    loss,norm=forward_backward(network,optimizer,group,parameters,device,scaler=scaler)
    if any(optimizer.state[p]["step"].item()!=1 for p in parameters):
        raise RuntimeError("El optimizador no registró exactamente una actualización")
    if not any(not torch.equal(p,previous) for p,previous in zip(parameters,initial)):
        raise RuntimeError("La actualización no modificó ningún parámetro LoRA")
    return dict(actualizaciones=1,perdida_antes=before,perdida_entrenamiento=loss,
                perdida_despues=evaluate_loss(network,group,device),gradiente=norm,
                escala_inicial=initial_scale,escala_final=scaler.get_scale() if scaler is not None else None)


def main():
    session_start=perf_counter()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--reanudar",action="store_true")
    parser.add_argument("--solo-prueba",action="store_true",help="Aplica una sola actualización y guarda el diagnóstico.")
    parser.add_argument("--precision",choices=("auto","fp16","bf16"),default="bf16")
    parser.add_argument("--perfil-t4-verificado",action="store_true",
                        help="Reutiliza la evidencia publicada de una T4 con PyTorch 2.14.1+cu130.")
    parser.add_argument("--recuperacion",action="store_true",help="Usa el corpus y la receta de la segunda fase.")
    args=parser.parse_args()
    if args.solo_prueba and args.reanudar:
        parser.error("La prueba de una actualización parte siempre del modelo oficial")
    device="cuda:0"
    try:
        dtype=cuda_dtype(args.precision)
        initial_memory=memory(device,minimum_gib=10)
        print(json.dumps(dict(gpu=torch.cuda.get_device_name(0),precision=str(dtype),
                              vram_antes=initial_memory)),flush=True)
    except RuntimeError as error:
        parser.error(str(error))
    torch.cuda.reset_peak_memory_stats(device)
    config_file=HERE/"config.json"
    original_config=json.loads(config_file.read_text())
    config=original_config.copy()
    if args.recuperacion:
        recovery=HERE.parent/"fase2"
        sys.path.insert(0,str(recovery))
        from corpus_recuperacion import FILES, load

        config=json.loads((recovery/"config.json").read_text())
        corpus=load()
        dataset={split:corpus[split] for split in ("train","validation")}
        source_files=FILES.values()
        print("Datos verificados: 72 entrenamiento · 30 validación · 27 reservados.",flush=True)
    else:
        dataset=audit()
        source_files=(REPLAY,EXTRA)
        print("Datos verificados: 151 entrenamiento · 35 validación · 64 históricos · 25 reservados.",flush=True)
    if dtype == torch.float16:
        config["sequence_limit"]=FP16_SEQUENCE_LIMIT
    out=args.output
    out.mkdir(parents=True,exist_ok=True)
    previous=sorted(out.glob("paso-*"))
    if not args.solo_prueba and (bool(previous)!=args.reanudar or (out/"final.json").exists()):
        parser.error("Usa una carpeta nueva o reanuda un piloto interrumpido")
    torch.manual_seed(config["seed"])
    torch.cuda.manual_seed_all(config["seed"])
    torch.set_num_threads(2)
    configure_cuda_math(dtype)
    torch.backends.cudnn.benchmark=False
    random.Random(config["seed"]).shuffle(dataset["train"])
    identity=dict(model=MODEL,revision=REV,base_sha256=SHA,config=config,
                  data={p.name:digest(p) for p in source_files},dtype=str(dtype).removeprefix("torch."),
                  torch=str(torch.__version__),gpu=torch.cuda.get_device_name(0),
                  train_ids_sha256=hashlib.sha256("\n".join(r["id"] for r in dataset["train"]).encode()).hexdigest())
    proof=out/"prueba-una-actualizacion.json"
    verified=json.loads(proof.read_text()) if proof.exists() else {}
    verified=(verified.get("experimento")==identity and verified.get("actualizaciones")==1)
    if args.solo_prueba and verified:
        print(f"Ya existe una prueba satisfactoria para este entorno: {proof}",flush=True)
        return
    verified_t4=(args.perfil_t4_verificado and identity["gpu"]=="Tesla T4"
                 and identity["torch"]=="2.14.1+cu130"
                 and digest(config_file)=="b76f7c1e15942d6825fbfab3345d6256b35b9004c0daa8460cb6c99c18f2fa51"
                 and all(config[key]==original_config[key] for key in ("rank","alpha","last_layers","targets","group_size"))
                 and config["sequence_limit"]==FP16_SEQUENCE_LIMIT)
    if dtype == torch.float16 and not (args.solo_prueba or verified or verified_t4):
        parser.error("Este entorno FP16 difiere de la T4 verificada y carece de informe compatible. "
                     "Usa --solo-prueba para validar esta configuración.")
    restore,state=latest_valid(out,previous,identity) if args.reanudar else (None,None)
    load_start=perf_counter()
    local_model=base_path()
    memory(device,minimum_gib=10)
    base,tokenizer=load_base(local_model,device,dtype)
    layer_types=base.config.text_config.layer_types
    if base.config.model_type!="qwen3_5" or (layer_types.count("linear_attention"),layer_types.count("full_attention"))!=(18,6):
        raise RuntimeError("La arquitectura cargada no coincide con Qwen3.5-2B híbrido")
    max_tokens=config["sequence_limit"]
    batches={split:[encode(tokenizer,SYSTEM,r,max_tokens) for r in rows] for split,rows in dataset.items()}
    names=targets(base,config)
    network,named=wrap(base,config,names,restore)
    parameters=list(named.values())
    optimizer=torch.optim.AdamW(parameters,lr=config["lr"])
    scaler=make_scaler(device,dtype)
    loaded_memory=memory(device,minimum_gib=3)
    load_seconds=perf_counter()-load_start
    print(json.dumps(dict(vram_despues_de_cargar=loaded_memory,max_tokens=config["sequence_limit"],
                          microbatch=1,acumulacion=config["group_size"],carga_s=load_seconds)),flush=True)
    group=config["group_size"]
    train=batches["train"]
    if args.solo_prueba:
        # Una sola actualización con las muestras más largas. Cada pasada usa una secuencia.
        longest=sorted(train,key=lambda batch:len(batch[0]),reverse=True)[:group]
        start=perf_counter()
        result=one_update(network,optimizer,parameters,longest,device,scaler)
        save(proof,dict(**result,experimento=identity,tokens=[len(batch[0]) for batch in longest],
                        atencion_lineal=18,atencion_completa=6,proyecciones_lora=len(names),
                        microbatch=1,segundos=perf_counter()-start,vram_antes=initial_memory,
                        vram_despues_de_cargar=loaded_memory,
                        vram_prueba=memory(device)))
        print(proof.read_text(),flush=True)
        return
    groups=[train[i:i+group] for i in range(0,len(train),group)]
    limit=min(len(groups),config["max_steps"])
    if state:
        print(f"Reanudando desde {restore.name}",flush=True)
        payload=torch.load(restore/"estado.pt",map_location="cpu",weights_only=True)
        optimizer.load_state_dict(payload["optimizer"])
        if scaler is not None:
            scaler.load_state_dict(payload["scaler"])
        torch.set_rng_state(payload["cpu_random"])
        torch.cuda.set_rng_state_all(payload["cuda_random"])
        restored=evaluate_loss(network,batches["validation"],device)
        if not math.isclose(restored,state["validacion"],rel_tol=1e-4,abs_tol=1e-4):
            raise ValueError("La pérdida restaurada difiere")
    else:
        value,norm=forward_backward(network,optimizer,train[:1],parameters,device,preflight=True,scaler=scaler)
        started=perf_counter()
        baseline=evaluate_loss(network,batches["validation"],device)
        state=dict(experiment=identity,paso=0,validacion_original=baseline,mejor_paso=None,mejor_perdida=None,
                   sin_mejora=0,train_steps=[],validaciones=[],gradiente_previo=norm,perdida_previa=value,
                   proyecciones=names,parametros=sum(p.numel() for p in parameters),
                   validacion_original_s=perf_counter()-started)
        print(json.dumps({k:state[k] for k in ("gradiente_previo","perdida_previa","validacion_original","parametros")}),flush=True)
    elapsed_before=state.get("tiempo_acumulado_s",0.0)
    prior_peak=state.get("vram_pico",{})
    state.setdefault("cargas_s",[]).append(load_seconds)
    for i in range(state["paso"],limit):
        if state["sin_mejora"]>=config["patience"]:
            break
        started=perf_counter()
        value,norm=forward_backward(network,optimizer,groups[i],parameters,device,scaler=scaler)
        step=i+1
        state["train_steps"].append(dict(paso=step,perdida=value,gradiente=norm,segundos=perf_counter()-started))
        if scaler is not None:
            state["train_steps"][-1]["escala"]=scaler.get_scale()
        print(json.dumps(state["train_steps"][-1]),flush=True)
        if step%config["verify_every"]!=0 and step!=limit:
            continue
        started=perf_counter()
        current=evaluate_loss(network,batches["validation"],device)
        state["validacion"]=current
        state["paso"]=step
        state["validaciones"].append(dict(paso=step,perdida=current,segundos=perf_counter()-started))
        best=state["mejor_perdida"]
        reference=state.get("referencia_paciencia",best)
        if best is None or current<best:
            state.update(mejor_paso=step,mejor_perdida=current)
        if reference is None or current<reference-config["min_delta"]:
            state.update(referencia_paciencia=current,sin_mejora=0)
        else:
            state["referencia_paciencia"]=reference
            state["sin_mejora"]+=1
        state["vram_pico"]={k:max(v,prior_peak.get(k,0)) for k,v in memory(device).items() if k.startswith("pico_")}
        state["tiempo_acumulado_s"]=elapsed_before+perf_counter()-session_start
        checkpoint(out,network,optimizer,state,scaler)
        print(json.dumps(dict(checkpoint=f"paso-{step:03d}",validacion=current,
                              mejor_paso=state["mejor_paso"],**state["vram_pico"])),flush=True)
    best_dir=out/f"paso-{state['mejor_paso']:03d}"
    save(out/"final.json",dict(mejor_checkpoint=best_dir.name,paso_final=state["paso"],
         ultimo_checkpoint=f"paso-{state['paso']:03d}",
         validation_original=state["validacion_original"],validation_checkpoint=state["mejor_perdida"],
         validation_ultimo=state["validacion"],vram_pico=state.get("vram_pico"),
         tiempo_acumulado_s=elapsed_before+perf_counter()-session_start,
         detenido_temprano=state["paso"]<limit,
         pico_cuda_reservado_bytes=max(torch.cuda.max_memory_reserved(),prior_peak.get("pico_reservado_bytes",0))))
    print((out/"final.json").read_text(),flush=True)


if __name__=="__main__":
    try:
        main()
    except torch.cuda.OutOfMemoryError as error:
        raise SystemExit("CUDA agotó la VRAM. Reinicia la sesión, vuelve a medir memoria y repite "
                         "solo la prueba. No continúes al piloto si persiste el error.") from error
