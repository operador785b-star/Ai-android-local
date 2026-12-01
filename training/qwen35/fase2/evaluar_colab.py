"""Compara los cuatro modelos en la T4 con los checkpoints privados existentes."""
import argparse
import json
import subprocess
import shutil
from pathlib import Path

from corpus_recuperacion import COUNTS, HERE
from ejecutar_colab import setup_verifiers
from estado import read_checkpoint
from preparar_colab import prepare


def run(work, content, *, segunda_generacion=False):
    content.mkdir(parents=True, exist_ok=True)
    training = work / "entrenamiento"
    results = work / "seleccion-segunda-generacion"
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
        if not all(path.is_file() and len(json.loads(path.read_text())["cases"]) == (COUNTS[bank] - 9 if "--reusar-control" in extra else COUNTS[bank]) for path in paths):
            subprocess.run((*command, "inferir", bank, str(directory), *parameters, *extra), check=True)
        review = directory / "revision.json"
        notes = ("--revision", str(review)) if review.exists() else ()
        subprocess.run((*command, "puntuar", bank, str(directory), *notes, *parameters, *extra),
                       check=True, env=verifiers)
        return not json.loads((directory / "hoja.json").read_text())

    validation = results / "validacion"
    if not run_bank("validation", validation, entries.values(), ("--reusar-control",)):
        print(f"Se completaron 84 respuestas nuevas junto a las 36 archivadas y la revisión pendiente en {validation}.", flush=True)
        return
    selection = validation / "seleccion.json"
    report = json.loads(selection.read_text())
    chosen = report["elegido"]
    if chosen is None and not segunda_generacion:
        print("Validación completa sin candidato. Piloto de recuperación pendiente.", flush=True)
        return
    if chosen is None:
        # El informe completo y las revisiones preceden a cualquier actualización.
        second = results / "piloto-02"
        if not (second / "final.json").is_file():
            resume = ["--reanudar"] if any(second.glob("paso-*")) else []
            subprocess.run((command[0], str(HERE.parent / "piloto/entrenar.py"), str(second),
                            "--recuperacion", "--precision", "fp16", "--perfil-t4-verificado", *resume),
                           check=True)
        def reference_rank(label):
            comparison = report["variantes"][label]["comparacion"]
            categories = comparison["categorias"]
            return (len(comparison["regresiones_protegidas"]), -categories["matematicas"]["piloto"],
                    -categories["programacion"]["piloto"], label)

        reference = min(("paso-008", "paso-024"), key=reference_rank)
        new_entries = {f"segundo-{path.name}": f"segundo-{path.name}={path}"
                       for path in sorted(second.glob("paso-*")) if path.is_dir()}
        if not new_entries:
            raise ValueError("Faltan checkpoints del segundo piloto.")
        second_validation = results / "validacion-piloto-02"
        second_validation.mkdir(parents=True, exist_ok=True)
        for label in ("original", reference):
            filename = f"respuestas-{label}.json"
            if not (second_validation / filename).exists():
                source = validation / filename
                tmp = second_validation / (filename + ".tmp")
                shutil.copyfile(source, tmp)
                tmp.replace(second_validation / filename)
        allowed = tuple(arg for label in new_entries for arg in ("--candidato", label))
        entries = {reference: entries[reference], **new_entries}
        if not run_bank("validation", second_validation, entries.values(), ("--pendientes-primero", *allowed)):
            print(f"Revisión pendiente en {second_validation}.", flush=True)
            return
        selection = second_validation / "seleccion.json"
        chosen = json.loads(selection.read_text())["elegido"]
    if chosen is None:
        print("La validación terminó sin candidato elegible.", flush=True)
        return
    final = results / "reserva"
    final.mkdir(exist_ok=True)
    identity = json.loads(selection.read_text())["variantes"][chosen]["adaptador"]
    lock = final / "adaptador-elegido.txt"
    try:
        with lock.open("x") as handle:
            handle.write(identity)
    except FileExistsError:
        if lock.read_text() != identity:
            raise ValueError("La reserva ya se abrió para otro adaptador.")
    run_bank("holdout", final, [entries[chosen]], ("--seleccion", str(selection)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("carpeta_piloto", type=Path)
    parser.add_argument("--entorno", type=Path, default=Path("/content"))
    parser.add_argument("--segunda-generacion", action="store_true",
                        help="Ejecuta un único piloto de recuperación si la validación completa lo justifica.")
    args = parser.parse_args()
    run(args.carpeta_piloto, args.entorno, segunda_generacion=args.segunda_generacion)
