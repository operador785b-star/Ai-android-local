"""Evalúa checkpoints existentes con la validación o la reserva de recuperación."""
import argparse
import json
import re
import sys
from pathlib import Path

from corpus_recuperacion import HERE, HASHES, load

sys.path.insert(0, str(HERE.parent / "piloto"))
from comparar_piloto import score, summary
from estado import read_checkpoint
from precision import configure_cuda_math, cuda_dtype
from puntuar import function

sys.path.insert(0, str(HERE.parent))
from evaluar import MODEL, REV, SHA, SYSTEM, base_path, infer, load_base, save, stop_ids


PROTECTED = {"matematicas", "programacion", "json", "instrucciones", "conocimiento", "espanol", "csv", "tablas"}
FORMATS = {"programacion", "json", "instrucciones", "csv", "tablas"}


def selection(path):
    record = json.loads(path.read_text())
    chosen = record["elegido"]
    if record["suite"] != HASHES["validation"] or chosen is None:
        raise ValueError("La reserva exige una selección favorable por validación.")
    variant = record["variantes"][chosen]
    if not variant["comparacion"]["elegible_validacion"]:
        raise ValueError("El adaptador seleccionado incumplió el control de validación.")
    return chosen, variant["adaptador"]


def checkpoints(entries):
    selected = {}
    for entry in entries:
        label, sep, raw_path = entry.partition("=")
        if not sep or not re.fullmatch(r"[a-zA-Z0-9_-]+", label) or label in selected or label == "original":
            raise ValueError(f"Checkpoint inválido: {entry}. Se espera alias=/ruta/paso-XXX.")
        path = Path(raw_path)
        state = read_checkpoint(path)
        identity = state["experiment"]
        if (identity["model"], identity["revision"], identity["base_sha256"]) != (MODEL, REV, SHA):
            raise ValueError(f"Modelo base distinto: {path}")
        selected[label] = (path, state["adapter_sha256"])
    if not selected:
        raise ValueError("Indica al menos un adaptador.")
    return selected


def generate(args, cases):
    import torch
    import transformers
    from peft import PeftModel

    variants = checkpoints(args.checkpoint)
    if args.banco == "holdout":
        label, expected_adapter = selection(args.seleccion)
        if set(variants) != {label} or variants[label][1] != expected_adapter:
            raise ValueError("La reserva solo admite el adaptador elegido por validación.")
    args.resultados.mkdir(parents=True, exist_ok=True)
    dtype = cuda_dtype("fp16")
    configure_cuda_math(dtype)
    torch.set_num_threads(2)
    device = "cuda:0"
    network, tokenizer = load_base(base_path(), device, dtype)
    eos, pad = stop_ids(network, tokenizer)
    metadata = dict(model=MODEL, revision=REV, weights_sha256=SHA, suite=HASHES[args.banco],
                    engine="transformers", transformers=transformers.__version__, torch=str(torch.__version__),
                    dtype="float16", gpu=torch.cuda.get_device_name(0), system=SYSTEM,
                    sampling="greedy", enable_thinking=False, use_cache=True, eos=eos, pad=pad)

    def evaluate(model, label, adapter):
        infer(model, tokenizer, cases, eos, pad, device, args.resultados / f"respuestas-{label}.json",
              dict(metadata, adapter_sha256=adapter))

    evaluate(network, "original", None)
    for index, (label, (path, adapter)) in enumerate(variants.items()):
        if index:
            network.load_adapter(path, adapter_name=label)
            network.set_adapter(label)
        else:
            network = PeftModel.from_pretrained(network, path, adapter_name=label)
        evaluate(network, label, adapter)


def classify(baseline, candidate, cases):
    report = summary(cases, {"original": baseline, "piloto": candidate})
    regressions = []
    for case in cases:
        key, topic = case["id"], case["category"]
        before, after = baseline[key], candidate[key]
        protected = (("correcto", topic in PROTECTED), ("formato", topic in FORMATS),
                     ("claridad", topic == "espanol"))
        regressions.extend(dict(id=key,metric=field) for field, protects in protected
                           if protects and before.get(field) and not after.get(field))
    primary = [report["categorias"][key] for key in ("matematicas", "programacion")]
    report["regresiones_protegidas"] = regressions
    report["elegible_validacion"] = report["cumple_cobertura"] and primary[0]["delta_pp"] > 0 and not regressions
    report["supera_umbral_exploratorio"] = report["elegible_validacion"] and all(x["delta_pp"] >= 8 for x in primary)
    return report


def check_compilers():
    references = {
        "python": "def probe(a, b):\n    return a - b",
        "javascript": "function probe(a, b) { return a - b; }",
        "kotlin": "fun probe(a: Int, b: Int): Int = a - b",
    }
    for language, source in references.items():
        contract = dict(language=language,name="probe",args=["a","b"],tests=[[[2,5],-3],[[7,2],5]])
        try:
            valid = function(source, contract)
        except OSError as error:
            raise RuntimeError(f"El entorno de {language} no pudo ejecutar la referencia.") from error
        if not valid:
            raise RuntimeError(f"Falló el control de {language}. Los resultados no se pueden calificar.")


def grade(args, cases):
    adapters = checkpoints(args.checkpoint) if args.checkpoint else {}
    if args.banco == "holdout":
        label, expected_adapter = selection(args.seleccion)
        paths = [args.resultados / f"respuestas-{name}.json" for name in ("original", label)]
    else:
        paths = sorted(args.resultados.glob("respuestas-*.json"))
        if adapters and {p.stem for p in paths} != {f"respuestas-{name}" for name in ("original", *adapters)}:
            raise ValueError("Faltan respuestas de alguno de los modelos esperados.")
    check_compilers()
    notes = json.loads(args.revision.read_text()) if args.revision else {}
    checked, missing = {}, {}
    common = None
    for path in paths:
        name = path.stem.removeprefix("respuestas-")
        data = json.loads(path.read_text())
        answers = data.pop("cases")
        adapter = data.pop("adapter_sha256")
        data.pop("peak_rss_kib")
        if data["suite"] != HASHES[args.banco] or (adapter is None) != (name == "original"):
            raise ValueError(f"Respuesta fuera del banco: {path.name}")
        if name in adapters and adapter != adapters[name][1]:
            raise ValueError(f"Respuesta de otro adaptador: {path.name}")
        profile = data["model"], data["revision"], data["weights_sha256"], data["dtype"], data["sampling"]
        if profile != (MODEL, REV, SHA, "float16", "greedy"):
            raise ValueError(f"Perfil inesperado: {path.name}")
        if args.banco == "holdout" and name == label and adapter != expected_adapter:
            raise ValueError("Las respuestas de la reserva pertenecen a otro adaptador.")
        signature = data, [row["prompt_tokens"] for row in answers]
        if common is not None and signature != common:
            raise ValueError("Se requieren idénticos parámetros de generación.")
        common = signature
        result = {}
        for case, answer in zip(cases, answers, strict=True):
            if (answer["id"] != case["id"] or answer["limit"] != case["max_tokens"]
                    or not 0 < answer["tokens"] <= answer["limit"]):
                raise ValueError(f"Pregunta o presupuesto inesperado: {answer['id']}")
            result[case["id"]] = score(case, answer, notes, missing)
        checked[name] = dict(adaptador=adapter, puntuaciones=result)
    if "original" not in checked or len(checked) < 2:
        raise ValueError("La comparación requiere original y al menos un checkpoint.")
    save(args.resultados / "hoja.json", missing)
    if missing:
        print(f"Revisión pendiente: {len(missing)} respuestas. Hoja guardada en {args.resultados / 'hoja.json'}.")
        return
    baseline = checked.pop("original")["puntuaciones"]
    for variant in checked.values():
        variant["comparacion"] = classify(baseline, variant["puntuaciones"], cases)
    eligible = [name for name, row in checked.items() if row["comparacion"]["elegible_validacion"]]

    def preference(alias):
        c = checked[alias]["comparacion"]["categorias"]
        return (-c["matematicas"]["piloto"], -c["programacion"]["piloto"],
                -sum(x["piloto"] for x in c.values()), alias)
    chosen = min(eligible, key=preference, default=None) if args.banco == "validation" else None
    output = "seleccion.json" if args.banco == "validation" else "informe.json"
    save(args.resultados / output, dict(suite=HASHES[args.banco], perfil=common[0],
                                        elegido=chosen, original=baseline, variantes=checked))
    print(args.resultados / output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("accion", choices=("inferir", "puntuar"))
    parser.add_argument("banco", choices=("validation", "holdout"))
    parser.add_argument("resultados", type=Path)
    parser.add_argument("--checkpoint", action="append", default=[])
    parser.add_argument("--revision", type=Path)
    parser.add_argument("--seleccion", type=Path)
    args = parser.parse_args()
    if args.banco == "holdout" and not args.seleccion:
        parser.error("Indica con --seleccion el informe de validación.")
    cases = load()[args.banco]
    (generate if args.accion == "inferir" else grade)(args, cases)
