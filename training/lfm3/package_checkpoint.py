"""Archive a completed TRL run with its real final adapter, optimizer and license."""
import argparse
import json
import os
import tempfile
import zipfile
from pathlib import Path
from corpus import HERE, digest


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("run", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--license", type=Path, required=True)
    args = cli.parse_args()
    run = args.run
    manifest = json.loads((run / "run.json").read_text())
    hashes = json.loads((HERE / "original-files.json").read_text())
    if digest(args.license) != hashes["LICENSE"]:
        raise ValueError("Licencia distinta de la revisión fijada")
    state = max(run.glob("checkpoint-*/trainer_state.json"), key=lambda p: int(p.parent.name.split("-")[-1]))
    step = json.loads(state.read_text())["global_step"]
    if step != int(state.parent.name.split("-")[-1]) or not (run / "metrics.json").is_file():
        raise ValueError("Ejecución incompleta")
    adapter = run / "adapter" / "adapter_model.safetensors"
    if digest(adapter) != digest(state.parent / adapter.name):
        raise ValueError("El último checkpoint no coincide con el adaptador final")
    checkpoint = state.parent.name
    notice = ("IA Local Android modificó los parámetros de LiquidAI/LFM3-1.7B mediante SFT con LoRA. "
              f"Revisión original {manifest['revision']}. Este checkpoint es para PEFT/TRL. "
              "Consulta el informe de evaluación antes de exportarlo para Android.\n")
    files = {"LICENSE": args.license, "run.json": run / "run.json", "metrics.json": run / "metrics.json",
             "adapter/adapter_config.json": run / "adapter" / "adapter_config.json",
             "adapter/adapter_model.safetensors": adapter}
    # Use one copy of the final weights. Restore the training checkpoint by copying
    # the adapter weights/config into checkpoint-N; all other trainer state is preserved.
    for name in ("optimizer.pt", "rng_state.pth", "scheduler.pt", "trainer_state.json", "training_args.bin"):
        files[f"{checkpoint}/{name}"] = state.parent / name
    if args.output.exists():
        raise FileExistsError(args.output)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        staged = Path(tmp) / "checkpoint.zip"
        with zipfile.ZipFile(staged, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
            for name, path in files.items():
                archive.write(path, name)
            archive.writestr("LEEME.txt", notice + f"\nPara reanudar, copia los dos archivos de adapter/ a {checkpoint}/ "
                             "y conserva run.json junto al directorio del checkpoint. Usa la misma receta y --resume.\n")
            archive.writestr("SHA256SUMS", "".join(f"{digest(p)}  {n}\n" for n, p in files.items()))
        with zipfile.ZipFile(staged) as archive:
            if archive.testzip():
                raise ValueError("Falló la comprobación del ZIP")
        os.rename(staged, args.output)


if __name__ == "__main__":
    main()
