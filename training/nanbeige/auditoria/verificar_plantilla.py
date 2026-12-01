"""Compara el Kotlin real del repositorio contra la plantilla oficial, sin pesos."""
import argparse
import base64
import json
import subprocess
import sys
import tempfile
from pathlib import Path

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from modelo import REV, SYSTEM, chat, loader, prompt, snapshot


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--metadata",type=Path)
    args=cli.parse_args()
    path=args.metadata or snapshot(False)
    _, tok=loader(path)
    source=D.parents[2]/"app/src/main/java/com/ialocal/android/inference"
    with tempfile.TemporaryDirectory() as d:
        compiled=Path(d)
        subprocess.run(["kotlinc",str(source/"EngineProfile.kt"),str(source/"ChatPrompt.kt"),
                        str(D/"Plantilla.kt"),"-d",d],check=True,timeout=45)
        result=subprocess.check_output(["kotlin","-classpath",str(compiled),
                                        "com.ialocal.android.inference.PlantillaKt"],text=True,timeout=10)
    profiles=[]
    for index, encoded in enumerate(result.splitlines()):
        actual=base64.b64decode(encoded).decode()
        sys_prompt=actual.split("<|im_start|>system\n",1)[1].split("<|im_end|>",1)[0]
        turns=chat("Prueba de plantilla")
        turns[0]["content"]=sys_prompt
        if index==1:
            turns[1:1]=[{"role":"user","content":"Hola"},{"role":"assistant","content":"¿En qué te ayudo?",
                          "reasoning_content":"Texto de prueba que no se conserva"}]
        clean=prompt(tok,turns)
        if actual!=clean:
            raise ValueError(repr((actual,clean)))
        native_tokens=tok.encode(clean,add_special_tokens=False)
        with_bos=tok.encode(clean,add_special_tokens=True)
        if with_bos!=[tok.bos_token_id,*native_tokens]:
            raise ValueError("Comportamiento BOS inesperado en el tokenizer HF")
        profiles.append({"prior_turns":index,"same_wire":True,"hf_tokens_without_auto_bos":len(native_tokens),
                         "hf_tokens_with_auto_bos":len(with_bos)})
    if len(profiles)!=2 or sys_prompt==SYSTEM:
        raise ValueError("El banco usa una instrucción de sistema propia")
    settings=json.loads((path/"generation_config.json").read_text())
    print(json.dumps(dict(revision=REV,bos=tok.bos_token_id,eos=tok.eos_token_id,app_system=sys_prompt,
                          evaluation_system=SYSTEM,hf_defaults={k:settings[k] for k in ("do_sample","top_k","top_p","temperature")},
                          cases=profiles),ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
