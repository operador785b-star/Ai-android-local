from pathlib import Path
import sys

D3=Path(__file__).resolve().parent
sys.path.insert(0,str(D3.parent))
from corpus import HERE, ROOT, key, rows, splits

FILES=(D3/"foco.jsonl",HERE/"examples.jsonl",HERE/"fase2/datos.jsonl")


def dataset(variant):
    sets=splits()
    old=sets["train"]
    previous=rows(FILES[2])
    focus=rows(FILES[0])
    replay=[old[i] for i in (2,6,13,17,18,20)] + [previous[i] for i in (0,12,15,16,23,25)]
    pool=focus + replay
    held=sets["validation"]+sum((rows(p) for p in (HERE/"holdout.jsonl",HERE/"transferencia-es.jsonl",
                                  HERE/"fase2/nuevas.jsonl",D3/"reserva.jsonl")),[])
    for p in (ROOT/"evaluation").glob("*.jsonl"):
        held.extend(r for r in rows(p) if "prompt" in r)
    prompts=[key(r["prompt"]) for r in pool]
    if (len(set(prompts))!=len(pool) or set(prompts)&{key(r["prompt"]) for r in held}
            or {r["family"] for r in pool}&{r.get("family") for r in held}):
        raise ValueError("Duplicación o solapamiento en particiones")
    train=focus[:18]+replay[:6] if variant=="E" else focus[:12]+replay
    if len(train)!=24:
        raise ValueError("Mezcla incompleta")
    return train,sets["validation"]
