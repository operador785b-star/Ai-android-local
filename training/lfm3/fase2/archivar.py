"""Archivo experimental con los tensores modificados respecto del paso 6."""
import argparse
import hashlib
import json
import os
import tempfile
import zipfile
from pathlib import Path

REF = "58947c723243ce14086e6a457a7b8c5bed232215d8ec60618cf185cd1c277865"
FILE = "adapter_model.safetensors"
NOTICE = ("IA Local Android modificó el adaptador PEFT del paso 6 mediante ajuste supervisado. "
          "Modelo de origen: LiquidAI/LFM3-1.7B, de Liquid AI, Inc. "
          "Véanse LICENSE y training.json para la licencia, revisión y cambios del experimento.\n")
EXTRAS = ("adapter_config.json", "LICENSE", "training.json")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def offsets(header):
    return {k: v["data_offsets"] for k, v in json.loads(header[8:]).items() if k != "__metadata__"}


def parts(blob):
    size = 8 + int.from_bytes(blob[:8], "little")
    head = blob[:size]
    return head, {k: memoryview(blob)[size+a:size+b] for k, (a,b) in offsets(head).items()}


def reference_parts(path):
    data = path.read_bytes()
    if sha(data) != REF:
        raise ValueError("Se requiere el paso 6 original")
    return parts(data)[1]


def pack(reference, folder, archive):
    previous = reference_parts(reference)
    blob = (folder / FILE).read_bytes()
    head, tensors = parts(blob)
    if tensors.keys() != previous.keys():
        raise ValueError("Adaptador incompatible")
    changed = sorted(k for k in tensors if tensors[k] != previous[k])
    metrics = json.loads((folder / "training.json").read_text())
    if not changed or metrics["adapter_sha256"] != sha(blob):
        raise ValueError("Pesos distintos de la ejecución")
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as z:
        z.writestr("manifest.json", json.dumps({"reference": REF, "sha256": sha(blob), "changed": changed}, indent=2))
        z.writestr("NOTICE.txt", NOTICE)
        z.writestr("header.bin", head)
        for k in changed:
            z.writestr("tensors/" + k, tensors[k])
        for name in EXTRAS:
            z.write(folder / name, name)
    print(len(changed), "tensores modificados")


def restore(reference, archive, output):
    previous = reference_parts(reference)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        folder = Path(tmp) / "adapter"
        folder.mkdir()
        manifest = json.loads(z.read("manifest.json"))
        changed = set(manifest["changed"])
        header = z.read("header.bin")
        layout = offsets(header)
        if manifest["reference"] != REF or layout.keys() != previous.keys() or not changed <= previous.keys():
            raise ValueError("Tensores o referencia incompatibles")
        with (folder / FILE).open("wb") as f:
            f.write(header)
            for k in sorted(layout, key=lambda k: layout[k][0]):
                f.write(z.read("tensors/" + k) if k in changed else previous[k])
        for name in (*EXTRAS, "NOTICE.txt"):
            (folder / name).write_bytes(z.read(name))
        with (folder / FILE).open("rb") as stream:
            result = hashlib.file_digest(stream, "sha256").hexdigest()
        if result != manifest["sha256"] or result != json.loads((folder / "training.json").read_text())["adapter_sha256"]:
            raise ValueError("El checkpoint reconstruido no coincide")
        os.rename(folder, output)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("pack", "restore"))
    cli.add_argument("reference", type=Path, help=FILE + " del paso 6")
    cli.add_argument("input", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    (pack if args.action == "pack" else restore)(args.reference, args.input, args.output)
