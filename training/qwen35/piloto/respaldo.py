"""Guarda y restaura los archivos del piloto cuando Drive no está disponible."""
import argparse
import os
import re
import shutil
import tempfile
from pathlib import Path
from zipfile import ZipFile

from estado import read_checkpoint, selected_checkpoints


CHECKPOINT_FILES = ("adapter_config.json", "adapter_model.safetensors", "estado.pt", "metricas.json")
TRAINING_FILES = ("final.json", "prueba-una-actualizacion.json")
EVAL_FILES = ("seleccion.json", "hoja-para-revisar.json", "revision.json", "comparacion.json")
EVAL_FILES += tuple(f"{bank}-{model}.json" for bank in ("historico", "nuevo")
                    for model in ("original", "mejor", "ultimo"))
MAX_BYTES = 512 * 2**20


def checkpoint_paths(training):
    return sorted(path for path in training.glob("paso-*")
                  if re.fullmatch(r"paso-[0-9]{3}", path.name))


def validate_training(training, checkpoints):
    if not checkpoints:
        raise ValueError("El respaldo requiere al menos un checkpoint.")
    experiment = read_checkpoint(checkpoints[0], optimizer=True)["experiment"]
    for checkpoint in checkpoints[1:]:
        if read_checkpoint(checkpoint, optimizer=True)["experiment"] != experiment:
            raise ValueError("El respaldo mezcla checkpoints de distintos pilotos.")
    if (training / "final.json").exists():
        selected_checkpoints(training)


def save_backup(work, target):
    training = work / "entrenamiento"
    checkpoints = checkpoint_paths(training)
    validate_training(training, checkpoints)
    members = [checkpoint / name for checkpoint in checkpoints for name in CHECKPOINT_FILES]
    for folder, names in ((training, TRAINING_FILES), (work / "evaluacion", EVAL_FILES)):
        members.extend(folder / name for name in names if (folder / name).is_file())
    if sum(path.stat().st_size for path in members) > MAX_BYTES:
        raise ValueError("El respaldo supera los 512 MiB.")
    with tempfile.TemporaryDirectory(dir=target.parent) as scratch:
        stage = Path(scratch) / target.name
        with ZipFile(stage, "w") as archive:
            for path in members:
                archive.write(path, path.relative_to(work).as_posix())
        os.replace(stage, target)


def allowed(name):
    parts = name.split("/")
    if len(parts) == 3:
        return (parts[0] == "entrenamiento" and re.fullmatch(r"paso-[0-9]{3}", parts[1])
                and parts[2] in CHECKPOINT_FILES)
    if len(parts) == 2:
        return ((parts[0] == "entrenamiento" and parts[1] in TRAINING_FILES)
                or (parts[0] == "evaluacion" and parts[1] in EVAL_FILES))
    return False


def restore_backup(source, work):
    if work.exists() and any(work.iterdir()):
        raise ValueError("Esta sesión ya tiene un piloto. Conserva sus archivos y reanúdalo con el paso 4.")
    with tempfile.TemporaryDirectory(dir=work.parent) as scratch, ZipFile(source) as archive:
        files = archive.infolist()
        names = {part.filename for part in files}
        if (len(names) != len(files) or len(files) > 64
                or sum(part.file_size for part in files) > MAX_BYTES
                or any(not allowed(part.filename) for part in files)):
            raise ValueError("El ZIP contiene archivos inesperados o supera el límite del respaldo.")
        stage = Path(scratch) / "restaurado"
        for part in files:
            dest = stage / part.filename
            dest.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(part) as reader, dest.open("wb") as writer:
                shutil.copyfileobj(reader, writer)
        training = stage / "entrenamiento"
        checkpoints = checkpoint_paths(training)
        validate_training(training, checkpoints)
        os.replace(stage, work)
    return checkpoints[-1].name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("guardar", "restaurar"))
    parser.add_argument("work", type=Path)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    if args.action == "guardar":
        save_backup(args.work, args.archive)
        print(f"Respaldo listo en {args.archive}")
    else:
        step = restore_backup(args.archive, args.work)
        print(f"Respaldo restaurado hasta {step}. Ejecuta el paso 4 para continuar.")


if __name__ == "__main__":
    main()
