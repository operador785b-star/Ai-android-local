"""Prueba CPU sin pesos oficiales. Usa la clase real y ejercita ambos tipos de atención."""
import argparse
import copy
import json
import tempfile
from pathlib import Path

import torch
from accelerate import init_empty_weights
from transformers import AutoConfig, AutoModelForImageTextToText, AutoTokenizer

from entrenar import HERE, SYSTEM, checkpoint, evaluate_loss, forward_backward, one_update, targets, wrap
from datos import sets, encode
from precision import FP16_SEQUENCE_LIMIT, make_scaler


def tiny_config(original):
    config=copy.deepcopy(original)
    text=config.text_config
    text.hidden_size=64
    text.intermediate_size=128
    text.num_hidden_layers=4
    text.layer_types=["linear_attention"]*3+["full_attention"]
    text.head_dim=32
    text.num_attention_heads=2
    text.num_key_value_heads=1
    text.linear_key_head_dim=16
    text.linear_value_head_dim=16
    text.linear_num_key_heads=2
    text.linear_num_value_heads=2
    text.vocab_size=128
    text.rope_parameters=dict(text.rope_parameters,partial_rotary_factor=0.5,mrope_section=[3,3,2])
    vision=config.vision_config
    vision.depth=1
    vision.hidden_size=32
    vision.intermediate_size=64
    vision.num_heads=4
    vision.out_hidden_size=64
    vision.num_position_embeddings=16
    return config


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("metadata",type=Path,help="Directorio local del tokenizer y config oficiales")
    cli.add_argument("--fp16",action="store_true",help="Ejercita la ruta escalada en CPU con pesos sintéticos")
    args=cli.parse_args()
    torch.manual_seed(42)
    torch.set_num_threads(2)
    plan=json.loads((HERE/"config.json").read_text())
    dtype=torch.float16 if args.fp16 else torch.bfloat16
    if args.fp16:
        plan["sequence_limit"]=FP16_SEQUENCE_LIMIT
    real=AutoConfig.from_pretrained(args.metadata,local_files_only=True)
    tokenizer=AutoTokenizer.from_pretrained(args.metadata,local_files_only=True)
    lengths={}
    for split,rows in sets().items():
        encoded=[encode(tokenizer,SYSTEM,r,plan["sequence_limit"]) for r in rows]
        lengths[split]=dict(filas=len(rows),max_tokens=max(len(x) for x,y in encoded),
                            min_supervision=min(sum(v!=-100 for v in y) for x,y in encoded))
    with init_empty_weights():
        shape_only=AutoModelForImageTextToText.from_config(real,attn_implementation="eager")
    real_names=targets(shape_only,plan)
    real_modules=dict(shape_only.named_modules())
    real_parameters=sum(plan["rank"]*(real_modules[n].in_features+real_modules[n].out_features) for n in real_names)
    small=tiny_config(real)
    network=AutoModelForImageTextToText.from_config(small,attn_implementation="eager").to(dtype)
    initial={k:v.clone() for k,v in network.state_dict().items()}
    model,named=wrap(network,plan,targets(network,plan))
    params=list(named.values())
    frozen=[(p,p.detach().clone()) for p in model.parameters() if not p.requires_grad]
    optimizer=torch.optim.AdamW(params,lr=plan["lr"])
    scaler=make_scaler("cpu",dtype)
    samples=[([1,6,5,4,3,2],[-100,-100,-100,4,3,2]),
             ([1,7,8,9,5,2],[-100,-100,-100,9,5,2])]
    _,warm=forward_backward(model,optimizer,samples[:1],params,"cpu",preflight=True,scaler=scaler)
    if args.fp16:
        # Fuerza un desbordamiento en el primer intento y comprueba que AdamW aún está vacío
        # cuando comienza el reintento con la escala menor.
        overflow_checks=[]
        def overflow_once(grad):
            if not overflow_checks:
                overflow_checks.append(scaler.get_scale())
                return torch.full_like(grad,float("inf"))
            if scaler.get_scale()!=overflow_checks[0]:
                assert scaler.get_scale()==overflow_checks[0]/2 and not optimizer.state
            return grad
        hook=params[0].register_hook(overflow_once)
    update=one_update(model,optimizer,params,samples,"cpu",scaler)
    if args.fp16:
        hook.remove()
        assert update["escala_final"]==update["escala_inicial"]/2
    if any(not torch.equal(p,before) for p,before in frozen):
        raise RuntimeError("Cambió un peso congelado")
    after=update["perdida_despues"]
    with tempfile.TemporaryDirectory() as tmp:
        state=dict(paso=1,validacion=after)
        path=checkpoint(Path(tmp),model,optimizer,state,scaler)
        reloaded=AutoModelForImageTextToText.from_config(small,attn_implementation="eager").to(dtype)
        reloaded.load_state_dict(initial)
        restored,_=wrap(reloaded,plan,targets(reloaded,plan),path)
        check=evaluate_loss(restored,samples,"cpu")
        payload=torch.load(path/"estado.pt",weights_only=True)
        if check!=after or not payload["optimizer"]["state"]:
            raise RuntimeError("No se restauró el checkpoint")
        if scaler is not None:
            restored_scaler=make_scaler("cpu",dtype)
            restored_scaler.load_state_dict(payload["scaler"])
            if restored_scaler.state_dict()!=scaler.state_dict():
                raise RuntimeError("No se restauró el estado de escalado")
        inputs=torch.tensor([[1,6,5,4]])
        with torch.no_grad():
            unmerged=restored(input_ids=inputs,use_cache=False).logits
            merged=restored.merge_and_unload().eval()
            result=merged(input_ids=inputs,use_cache=False).logits
        torch.testing.assert_close(result,unmerged,rtol=0.025,atol=0.015)
        tokens=merged.generate(input_ids=inputs,attention_mask=torch.ones_like(inputs),
                               max_new_tokens=2,do_sample=False,eos_token_id=2,pad_token_id=0)
        if not 1<=tokens.shape[1]-inputs.shape[1]<=2:
            raise RuntimeError("Generación sintética inesperada")
    print(json.dumps(dict(dispositivo="cpu",pesos="sintéticos en prueba de gradientes",
          configuracion_oficial=dict(lineal=real.text_config.layer_types.count("linear_attention"),
          completa=real.text_config.layer_types.count("full_attention"),modulos_lora=len(real_names),
          parametros_lora=real_parameters,proyecciones=real_names),
          precision=str(dtype),longitudes=lengths,prueba=dict(pasos=1,gradiente_previo=warm,**update,
          validacion_restaurada=check,pesos_base_congelados=True,restauracion_exacta=True,fusion_verificada=True,
          cache_generacion=True,recuperacion_overflow=args.fp16)),ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
