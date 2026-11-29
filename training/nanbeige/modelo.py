import hashlib
import json
from pathlib import Path

from huggingface_hub import snapshot_download

HERE = Path(__file__).resolve().parent
REPO = "Nanbeige/Nanbeige4.2-3B"
REV = "b82e54bd609793562a75cbf9337970a93369eab5"
SYSTEM = "Eres IA Local. Responde en español y respeta el formato solicitado."
PREFIX = "<think>\n\n</think>\n\n"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def snapshot(weights):
    hashes = json.loads((HERE / "original.json").read_text())
    files = {name: sha for name, sha in hashes.items() if weights or not name.endswith(".safetensors")}
    path = Path(snapshot_download(REPO, revision=REV, allow_patterns=list(files)))
    for name, sha in files.items():
        if digest(path / name) != sha:
            raise ValueError(f"SHA-256 inesperado: {name}")
    return path


def loader(path):
    from transformers import AutoConfig, AutoTokenizer

    config = AutoConfig.from_pretrained(path, trust_remote_code=True, local_files_only=True)
    tokenizer = AutoTokenizer.from_pretrained(path, use_fast=False, local_files_only=True)
    if (config.model_type, config.num_hidden_layers, config.num_loops) != ("nanbeige", 22, 2):
        raise ValueError("Arquitectura distinta a Nanbeige 4.2")
    if (config.bos_token_id, config.eos_token_id) != (tokenizer.bos_token_id, tokenizer.eos_token_id):
        raise ValueError("BOS o EOS distintos")
    messages = chat("Prueba")
    expected = "<|im_start|>system\n" + SYSTEM + "<|im_end|>\n<|im_start|>user\nPrueba<|im_end|>\n<|im_start|>assistant\n" + PREFIX
    if prompt(tokenizer, messages) != expected:
        raise ValueError("La plantilla difiere del perfil Nanbeige en la app")
    return config, tokenizer


def chat(message):
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": message}]


def prompt(tokenizer, messages, generating=True):
    return tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=generating,
                                         enable_thinking=False, preserve_thinking=False)


def model(path, device):
    import torch
    from transformers import AutoModelForCausalLM

    network, loading = AutoModelForCausalLM.from_pretrained(
        path, trust_remote_code=True, local_files_only=True, use_safetensors=True,
        device_map={"": device}, torch_dtype=torch.bfloat16, attn_implementation="eager",
        output_loading_info=True)
    if any(loading[k] for k in ("missing_keys", "unexpected_keys", "mismatched_keys", "error_msgs")):
        raise ValueError(loading)
    return network


if __name__ == "__main__":
    import sys
    path = snapshot("--weights" in sys.argv)
    config, tok = loader(path)
    print(path)
