"""Instala las dependencias del piloto conservando el PyTorch de Colab."""
import argparse
import subprocess
import sys
from pathlib import Path

import torch


REQUIREMENTS = Path(__file__).with_name("requirements.txt").resolve()


def prepare(env_dir, log_path, *, require_cuda=True):
    if require_cuda and not torch.cuda.is_available():
        raise RuntimeError("Activa GPU T4 en Colab y ejecuta de nuevo Comprobar GPU.")

    python = env_dir / "bin/python"
    # Repara la configuración de un entorno anterior sin borrar sus paquetes.
    subprocess.run(
        (sys.executable, "-m", "venv", "--system-site-packages", "--without-pip", str(env_dir)),
        check=True,
    )

    version = str(torch.__version__)
    constraint = env_dir / "torch-colab.txt"
    constraint.write_text(f"torch=={version}\n", encoding="utf-8")
    command = (
        # El pip de Colab instala dentro del entorno aunque allí no exista pip.
        sys.executable, "-m", "pip", "--python", str(python),
        "--isolated", "--disable-pip-version-check",
        "install", "--index-url", "https://pypi.org/simple", "--only-binary", ":all:",
        "--retries", "4", "--timeout", "30", "--progress-bar", "off",
        "-c", str(constraint), "-r", str(REQUIREMENTS),
    )
    print(f"Python {sys.version.split()[0]} · PyTorch {version}", flush=True)
    with log_path.open("w", encoding="utf-8") as log, subprocess.Popen(
        command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace",
    ) as process:
        for line in process.stdout:
            print(line, end="", flush=True)
            log.write(line)
        if process.wait() != 0:
            raise RuntimeError(f"Falló la instalación. El motivo aparece arriba. Registro: {log_path}")

    # PEFT consulta este backend opcional incluso para nn.Linear sin cuantizar.
    # Se aísla únicamente en el entorno de LoRA denso del cuaderno.
    purelib = Path(subprocess.check_output(
        (str(python), "-c", "import sysconfig; print(sysconfig.get_path('purelib'))"),
        text=True,
    ).strip()).resolve()
    if not purelib.is_relative_to(env_dir.resolve()):
        raise RuntimeError("No se encontró el directorio de paquetes del entorno del piloto.")
    (purelib / "ia_local_lora_denso.pth").write_text(
        'import sys; sys.modules["torchao"] = None\n', encoding="utf-8",
    )

    probe = """
import sys
from pathlib import Path
import torch
import transformers
import peft
from peft import LoraConfig, get_peft_model

if torch.__version__ != sys.argv[1] or Path(torch.__file__).resolve() != Path(sys.argv[2]):
    raise RuntimeError("El entorno del piloto debe usar el mismo PyTorch que Colab.")
if sys.argv[3] == "True" and not torch.cuda.is_available():
    raise RuntimeError("CUDA no está disponible en el entorno del piloto.")
probe = get_peft_model(torch.nn.Sequential(torch.nn.Linear(4, 4)), LoraConfig(r=2, target_modules=["0"]))
if not any("lora_A" in name and param.requires_grad for name, param in probe.named_parameters()):
    raise RuntimeError("PEFT no creó la proyección LoRA en la prueba de dependencias.")
print(f"Dependencias listas. LoRA denso comprobado · PyTorch {torch.__version__} · "
      f"Transformers {transformers.__version__} · PEFT {peft.__version__}")
"""
    subprocess.run(
        (str(python), "-c", probe, version, str(Path(torch.__file__).resolve()), str(require_cuda)),
        check=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("entorno", type=Path)
    parser.add_argument("registro", type=Path)
    args = parser.parse_args()
    try:
        prepare(args.entorno, args.registro)
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Preparación detenida. {error}\n")


if __name__ == "__main__":
    main()
