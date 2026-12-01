"""Datos de recuperación y control de separación antes de un futuro ajuste."""
import hashlib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "piloto"))
from datos import audit, normalize, reserved_paths, rows

FILES = {
    "train": HERE / "entrenamiento.jsonl",
    "validation": HERE / "validacion.jsonl",
    "holdout": HERE / "reserva.jsonl",
}
HASHES = {
    "train": "9bce11f582836f8810c6b4c056af24b9c1cbffbe810ad086bd49108021ecf558",
    "validation": "6a6e58bdd9ba99cab2915c8f5c01c57c13815f7964b2ce0b223e93ba030117b5",
    "holdout": "942a053f5807197f2635813d1a2a8f459f0a0814588144a63d5d30ec91ff22a1",
}
COUNTS = {"train": 72, "validation": 30, "holdout": 27}


def pattern(prompt):
    return re.sub(r"\b[0-9]+\b", "#", normalize(prompt))


def load():
    v1 = audit()
    replay = {row["id"]: row for row in v1["train"]}
    protected = {pattern(row["prompt"]) for path in reserved_paths() for row in rows(path) if "prompt" in row}
    old_prompts = {pattern(row["prompt"]) for split in v1.values() for row in split}
    data = {}
    ids, seen, families = set(), set(), {}
    for split, path in FILES.items():
        if hashlib.sha256(path.read_bytes()).hexdigest() != HASHES[split]:
            raise ValueError(f"Huella inesperada: {path.name}")
        split_rows = rows(path)
        if len(split_rows) != COUNTS[split]:
            raise ValueError(f"Partición incompleta: {path.name}")
        data[split] = split_rows
        for row in split_rows:
            key = pattern(row["prompt"])
            if row["split"] != split or row["id"] in ids or key in protected:
                raise ValueError(f"Ejemplo fuera de su partición o reservado: {row['id']}")
            if key in seen or families.setdefault(row["family"], split) != split:
                raise ValueError(f"Enunciado repetido o solapamiento de familia: {row['id']}")
            seen.add(key)
            ids.add(row["id"])
            if "source" in row:
                original = replay[row["source"]]
                if split != "train" or {k: row[k] for k in original if k != "category"} != {
                    k: v for k, v in original.items() if k != "category"
                }:
                    raise ValueError(f"Referencia de repetición inválida: {row['id']}")
            elif key in old_prompts:
                raise ValueError(f"Ejemplo nuevo duplicado con el corpus del piloto: {row['id']}")
            if ("answer" in row) != (split != "holdout"):
                raise ValueError(f"Separación de respuestas incorrecta: {row['id']}")
    return data
