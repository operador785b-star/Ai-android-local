"""Prueba de integración barata con pesos sintéticos y el tokenizer oficial."""
import argparse
import json
import tempfile
from pathlib import Path

import torch
from peft import LoraConfig, PeftModel, get_peft_model
from transformers import AutoModelForCausalLM

from modelo import loader, snapshot
from piloto import datasets, encoded


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--metadata", type=Path)
    args = cli.parse_args()
    torch.set_num_threads(2)
    torch.manual_seed(42)
    path = args.metadata or snapshot(False)
    config, tokenizer = loader(path)
    train, validation = datasets()
    lengths = [encoded(tokenizer,row,"cpu")[0].shape[-1] for row in train+validation]
    config.hidden_size = 32
    config.head_dim = config.kv_channels = 8
    config.num_attention_heads = 4
    config.num_key_value_heads = 2
    config.num_hidden_layers = 2
    config.intermediate_size = 64
    config._attn_implementation = "eager"
    network = AutoModelForCausalLM.from_config(config,trust_remote_code=True).bfloat16()
    sample = tokenizer("Hola",add_special_tokens=False,return_tensors="pt")
    with torch.inference_mode():
        generated = network.eval().generate(**sample,max_new_tokens=2,do_sample=False)
    if generated.shape[-1] <= sample.input_ids.shape[-1]:
        raise RuntimeError("El modelo de prueba no generó tokens")
    config = LoraConfig(r=4,lora_alpha=8,task_type="CAUSAL_LM",target_modules=["q_proj","down_proj"],
                        layers_to_transform=[1])
    tuned = get_peft_model(network,config)
    tuned.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant":False})
    params = [p for p in tuned.parameters() if p.requires_grad]
    ids, labels = encoded(tokenizer,train[0],"cpu")
    tuned.train()
    optimizer = torch.optim.AdamW(params,lr=1e-4)
    loss = tuned(input_ids=ids,labels=labels,use_cache=False).loss
    loss.backward()
    grad = torch.nn.utils.clip_grad_norm_(params,1.0,error_if_nonfinite=True).item()
    if grad <= 0:
        raise RuntimeError("Gradiente vacío")
    optimizer.step()
    with tempfile.TemporaryDirectory() as d:
        tuned.save_pretrained(d,save_embedding_layers=False)
        with torch.inference_mode():
            expected = tuned.eval()(input_ids=ids,use_cache=False).logits
            restored = PeftModel.from_pretrained(tuned.unload(),d)
            actual = restored(input_ids=ids,use_cache=False).logits
            merged = restored.merge_and_unload()
            merged_result = merged(input_ids=ids,use_cache=False).logits
        torch.testing.assert_close(actual,expected,rtol=0,atol=0)
        # La fusión redondea la actualización dentro de la matriz BF16.
        torch.testing.assert_close(merged_result,expected,rtol=0.02,atol=0.02)
    print(json.dumps(dict(architecture=type(network).__name__,loops=2,training_rows=len(train),
                          validation_rows=len(validation),max_tokens=max(lengths),grad_norm=grad,
                          adapter_restore="exact",merged="BF16 tolerance 0.02",synthetic=True),indent=2))


if __name__=="__main__":
    main()
