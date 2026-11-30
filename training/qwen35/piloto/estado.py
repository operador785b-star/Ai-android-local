"""Validación de checkpoints y selección fijada antes de la evaluación."""
import hashlib
import json
import math
import re
import tempfile
from pathlib import Path


def read_checkpoint(path, *, optimizer=False):
    if not re.fullmatch(r"paso-[0-9]{3}", path.name):
        raise ValueError(f"Nombre de checkpoint inválido: {path.name}")
    info = json.loads((path / "metricas.json").read_text())
    if not isinstance(info, dict) or info.get("paso") != int(path.name[5:]):
        raise ValueError(f"Paso inconsistente: {path.name}")
    if (not isinstance(info.get("experiment"), dict) or not isinstance(info.get("validacion"), (int, float))
            or not math.isfinite(info["validacion"])):
        raise ValueError(f"Métricas incompletas: {path.name}")
    files = {"adapter_model.safetensors": "adapter_sha256"}
    if optimizer:
        files["estado.pt"] = "optimizer_sha256"
    if "config_sha256" in info:
        files["adapter_config.json"] = "config_sha256"
    else:
        json.loads((path / "adapter_config.json").read_text())
    for file, field in files.items():
        with (path / file).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != info.get(field):
                raise ValueError(f"Huella incorrecta: {path.name}/{file}")
    return info


def latest_valid(out, paths, identity):
    damaged = []
    for path in reversed(paths):
        try:
            info = read_checkpoint(path, optimizer=True)
        except (OSError, ValueError, UnicodeError) as error:
            damaged.append(path)
            print(f"Checkpoint incompleto {path.name}: {error}", flush=True)
            continue
        if info["experiment"] != identity:
            raise ValueError(f"El checkpoint {path.name} pertenece a otro entorno o experimento")
        if damaged:
            backup = Path(tempfile.mkdtemp(prefix="checkpoints-incompletos-", dir=out))
            for invalid in damaged:
                invalid.rename(backup / invalid.name)
            print(f"Checkpoints incompletos conservados en {backup.name}", flush=True)
        return path, info
    raise ValueError("No se encontró un checkpoint válido para reanudar")


def selected_checkpoints(out):
    final = json.loads((out / "final.json").read_text())
    names = {"mejor": final["mejor_checkpoint"],
             "ultimo": final.get("ultimo_checkpoint", f"paso-{final['paso_final']:03d}")}
    if names["ultimo"] != f"paso-{final['paso_final']:03d}":
        raise ValueError("El último checkpoint no coincide con el paso final")
    selected = {}
    experiment = None
    for role, name in names.items():
        if not re.fullmatch(r"paso-[0-9]{3}", name):
            raise ValueError(f"Nombre de checkpoint inválido: {name}")
        state = read_checkpoint(out / name)
        if experiment is not None and state["experiment"] != experiment:
            raise ValueError("Los checkpoints no pertenecen al mismo piloto")
        experiment = state["experiment"]
        selected[role] = {"checkpoint": name, "adapter_sha256": state["adapter_sha256"],
                          "perdida_validacion": state["validacion"]}
    if selected["mejor"]["checkpoint"] > selected["ultimo"]["checkpoint"]:
        raise ValueError("El mejor paso es posterior al paso final")
    return experiment, selected
