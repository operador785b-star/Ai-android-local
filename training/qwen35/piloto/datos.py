"""Corpus reproducible; compara los enunciados con todos los bancos reservados."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
NAN = ROOT / "training/nanbeige"
REPLAY = NAN / "auditoria/corpus-propuesto.jsonl"
EXTRA = HERE / "ampliacion.jsonl"
NEW = HERE / "evaluacion.jsonl"
ARCHIVE = NAN / "definitiva/casos.jsonl"

sys.path.insert(0, str(NAN / "auditoria"))
from corpus_propuesto import normalize


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def sets():
    evidence = rows(REPLAY) + rows(EXTRA)
    banks = [NEW, ARCHIVE, NAN/"reserva.jsonl", NAN/"control.jsonl", NAN/"auditoria/casos.jsonl"]
    banks += sorted((ROOT/"evaluation").glob("*.jsonl"))
    lfm = ROOT/"training/lfm3"
    banks += [lfm/p for p in ("holdout.jsonl","transferencia-es.jsonl","fase2/nuevas.jsonl","fase3/reserva.jsonl")]
    hold = {normalize(r["prompt"]) for path in banks for r in rows(path) if "prompt" in r}
    seen, families = set(), {}
    for row in evidence:
        p = normalize(row["prompt"])
        if (p in seen or p in hold or
            row["split"] != families.setdefault(row["family"],row["split"])):
            raise ValueError(f"Duplicación o contaminación de particiones: {row['id']}")
        seen.add(p)
    return {s:[row for row in evidence if row["split"]==s] for s in ("train","validation")}


def encode(tokenizer, system, row, maximum):
    turns = [{"role":"system","content":system},{"role":"user","content":row["prompt"]}]
    options = dict(tokenize=False, enable_thinking=False)
    prefix = tokenizer.apply_chat_template(turns, add_generation_prompt=True, **options)
    completed = tokenizer.apply_chat_template(turns+[{"role":"assistant","content":row["answer"]}],
                                              add_generation_prompt=False, **options)
    if not completed.startswith(prefix) or not completed.endswith("<|im_end|>\n"):
        raise ValueError(f"Plantilla incompatible: {row['id']}")
    start = tokenizer.encode(prefix,add_special_tokens=False)
    ids = tokenizer.encode(completed[:-1],add_special_tokens=False)
    if ids[:len(start)]!=start or ids[-1]!=tokenizer.eos_token_id or len(ids)>maximum:
        raise ValueError(f"Frontera o longitud incompatible: {row['id']} ({len(ids)} tokens)")
    return ids, [-100]*len(start)+ids[len(start):]
