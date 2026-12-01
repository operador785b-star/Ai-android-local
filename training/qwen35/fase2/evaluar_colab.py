"""Compara los cuatro modelos en la T4 con los checkpoints privados existentes."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

from corpus_recuperacion import COUNTS, HERE
from ejecutar_colab import setup_verifiers
from estado import read_checkpoint
from preparar_colab import prepare


def run(work, content):
    training = work / "entrenamiento"
    results = work / "seleccion-checkpoints-t4"
    labels = ("paso-008", "paso-024", "paso-038")
    entries = {label: f"{label}={training / label}" for label in labels}
    for label in labels:
        read_checkpoint(training / label)

    env = content / "ia-local-qwen-venv-v2"
    prepare(env, content / "ia-local-qwen-pip.log")
    command = (str(env / "bin/python"), str(HERE / "evaluar_recuperacion.py"))
    verifiers = setup_verifiers(content)

    def run_bank(bank, directory, adapters, extra=()):
        parameters = tuple(value for entry in adapters for value in ("--checkpoint", entry))
        names = ("original", *(entry.partition("=")[0] for entry in adapters))
        paths = [directory / f"respuestas-{label}.json" for label in names]
        if not all(path.is_file() and len(json.loads(path.read_text())["cases"]) == COUNTS[bank] for path in paths):
            subprocess.run((*command, "inferir", bank, str(directory), *parameters, *extra), check=True)
        review = directory / "revision.json"
        notes = ("--revision", str(review)) if review.exists() else ()
        subprocess.run((*command, "puntuar", bank, str(directory), *notes, *parameters, *extra),
                       check=True, env=verifiers)
        return not json.loads((directory / "hoja.json").read_text())

    validation = results / "validacion"
    if not run_bank("validation", validation, entries.values()):
        print(f"Se guardaron las 120 respuestas y la revisión pendiente en {validation}.", flush=True)
        return
    selection = validation / "seleccion.json"
    chosen = json.loads(selection.read_text())["elegido"]
    if chosen is None:
        print("Ningún checkpoint superó los criterios. La reserva sigue cerrada.", flush=True)
        return
    run_bank("holdout", results / "reserva", [entries[chosen]], ("--seleccion", str(selection)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("carpeta_piloto", type=Path)
    run(parser.parse_args().carpeta_piloto, Path("/content"))
