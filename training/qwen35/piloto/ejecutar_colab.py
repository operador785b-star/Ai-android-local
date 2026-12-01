"""Entrena, reanuda y evalúa un único piloto Qwen en una carpeta de Drive."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

from datos import HERE, SUITES, audit, rows
from estado import selected_checkpoints
from precision import cuda_dtype
from preparar_colab import prepare


def evaluation_complete(training, results):
    plan = results / "seleccion.json"
    if not plan.is_file():
        return False
    experiment, selected = selected_checkpoints(training)
    selection = json.loads(plan.read_text())
    if selection["experimento"] != experiment or selection["checkpoint"] != selected:
        raise ValueError("La evaluación guardada corresponde a otros checkpoints.")
    for label, suite in SUITES.items():
        total = len(rows(suite))
        for model in ("original", "mejor", "ultimo"):
            path = results / f"{label}-{model}.json"
            if not path.is_file() or len(json.loads(path.read_text())["cases"]) != total:
                return False
    return True


def setup_verifiers(content):
    tool_dir = content / "ia-local-kotlin"
    kotlin = tool_dir / "kotlinc/bin/kotlinc"
    if not kotlin.is_file():
        tool_dir.mkdir(exist_ok=True)
        archive = tool_dir / "kotlin.zip"
        subprocess.run(("apt-get", "-qq", "update"), check=True)
        subprocess.run(("apt-get", "-qq", "install", "-y", "openjdk-17-jre-headless", "nodejs", "unzip"), check=True)
        subprocess.run(("curl", "-fsSL", "--retry", "3",
                        "https://github.com/JetBrains/kotlin/releases/download/v2.0.20/kotlin-compiler-2.0.20.zip",
                        "-o", str(archive)), check=True)
        with archive.open("rb") as stream:
            expected = "5f5d2a8ad6a718a002acd0775b67a9e27035872fdbd4b0791e3cb3ea00095931"
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError("La descarga del compilador Kotlin no coincide con la huella fijada.")
        subprocess.run(("unzip", "-oq", str(archive), "-d", str(tool_dir)), check=True)
    return {**os.environ, "PATH": str(kotlin.parent) + os.pathsep + os.environ["PATH"]}


def run(work, content):
    audit()
    training = work / "entrenamiento"
    evaluation = work / "evaluacion"
    final = training / "final.json"
    finished = final.is_file()
    evaluated = finished and evaluation_complete(training, evaluation)
    if not evaluated:
        cuda_dtype("fp16")
        if shutil.disk_usage(content).free < 10 * 10**9:
            raise RuntimeError("El entorno de Colab requiere 10 GB de espacio local libre.")

    env = content / "ia-local-qwen-venv-v2"
    print("Preparando dependencias", flush=True)
    prepare(env, content / "ia-local-qwen-pip.log", require_cuda=not evaluated)
    python = env / "bin/python"
    if not finished:
        training.mkdir(parents=True, exist_ok=True)
        report_name = "prueba-una-actualizacion.json"
        report_local = content / "ia-local-qwen-resultado" / report_name
        report_drive = training / report_name
        if report_local.is_file() and not report_drive.exists():
            shutil.copyfile(report_local, report_drive)
        resume = ("--reanudar",) if any(training.glob("paso-*")) else ()
        print("Reanudando el piloto" if resume else "Entrenando el piloto", flush=True)
        subprocess.run((str(python), str(HERE / "entrenar.py"), str(training),
                        "--precision", "fp16", "--perfil-t4-verificado", *resume), check=True)
    print(f"Piloto completado. Resumen en {final}", flush=True)

    if not evaluated:
        print("Evaluando original, mejor y último", flush=True)
        subprocess.run((str(python), str(HERE / "evaluar_pareja.py"), str(training), str(evaluation)), check=True)
    print("Verificando las respuestas", flush=True)
    tools = setup_verifiers(content)
    review = evaluation / "revision.json"
    options = ("--revision", str(review)) if review.is_file() else ()
    subprocess.run((str(python), str(HERE / "comparar_piloto.py"), str(evaluation), "--guardar", *options),
                   check=True, env=tools)
    print(f"Resultados guardados en {evaluation}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    run(args.work, Path("/content"))
