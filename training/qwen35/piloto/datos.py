"""Corpus reproducible; compara los enunciados con todos los bancos reservados."""
import hashlib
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
SUITES = {"historico": ARCHIVE, "nuevo": NEW}
FROZEN = {
    REPLAY: "e26d937e21934987551c7f8985945137c3ad7009b77b9a037929e14d71d30c1a",
    EXTRA: "20b79792fc80ac8db24c34b2ed1b76d62044e61c686684bdd2d2893704595155",
    ARCHIVE: "a6ae21ea84a20533507a2f16997650e9d82a67936db44cf189863dd8444f473a",
    NEW: "190c6f58dd233f092d2a3f09ebb29740c89c4f70882c17407583c8606590b192",
}

sys.path.insert(0, str(NAN / "auditoria"))
from corpus_propuesto import normalize


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def audit():
    for path, expected in FROZEN.items():
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Huella distinta al corpus fijado: {path.relative_to(ROOT)}")
    corpus = sets()
    if {key: len(items) for key, items in corpus.items()} != {"train": 151, "validation": 35}:
        raise ValueError("Tamaños de entrenamiento o validación distintos al piloto verificado")
    reserved = [rows(ARCHIVE), rows(NEW)]
    training = corpus["train"] + corpus["validation"]
    questions = reserved[0] + reserved[1]
    if [len(items) for items in reserved] != [64, 25] or len({r["id"] for r in questions}) != 89:
        raise ValueError("Tamaños o identificadores inválidos en los bancos reservados")
    if (len({r["id"] for r in training}) != len(training)
            or len({normalize(r["prompt"]) for r in questions}) != len(questions)):
        raise ValueError("Identificadores o enunciados duplicados")
    return corpus


def reserved_paths():
    banks = [NEW, ARCHIVE, NAN/"reserva.jsonl", NAN/"control.jsonl", NAN/"auditoria/casos.jsonl"]
    banks += sorted((ROOT/"evaluation").glob("*.jsonl"))
    lfm = ROOT/"training/lfm3"
    banks += [lfm/p for p in ("holdout.jsonl","transferencia-es.jsonl","fase2/nuevas.jsonl","fase3/reserva.jsonl")]
    return banks


def sets():
    evidence = rows(REPLAY) + rows(EXTRA)
    banks = reserved_paths()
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
