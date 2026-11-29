"""Comparación pareada de los cinco estados a partir de respuestas completas."""
import argparse
import json
import sys
import re
from pathlib import Path

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent))
sys.path.insert(0, str(D.parents[2] / "evaluation"))
from corpus import HERE, SYSTEM, digest, rows
from base import REV
from run import json_scores

SUITES = {"historico": HERE / "holdout.jsonl", "transferencia": HERE / "transferencia-es.jsonl",
          "nuevas": D / "nuevas.jsonl"}
MODELS = ("original", "paso6", "paso12", "A", "B")
LEGACY = {"historico": ["base-bf16", "trl-step6-bf16", "trl-pilot-bf16"],
          "transferencia": ["transferencia-base", "transferencia-paso06", "transferencia-paso12"]}
REF = [None, "58947c723243ce14086e6a457a7b8c5bed232215d8ec60618cf185cd1c277865",
       "d80dae56db33744e3901d49c74c9bbb01a3bc48769bd2b9752176e559cb10a53"]


def read(path):
    return json.loads(path.read_text())


def csv_con_comillas_validas(text):
    # Estos casos contienen registros de una línea y campos con comas o comillas.
    field = r'(?:[^,"\r\n]*|"(?:[^"\r\n]|"")*")'
    line = re.compile(field + "(?:," + field + ")*")
    return all(line.fullmatch(row) for row in text.strip().splitlines())


def collect(directory):
    summary = {}
    hashes = REF + [read(directory / m / "training.json")["adapter_sha256"] for m in MODELS[3:]]
    for suite, path in SUITES.items():
        cases = rows(path)
        profiles = {}
        for i, model in enumerate(MODELS):
            source = (HERE / "reports" / (LEGACY[suite][i] + ".json") if i < 3 and suite in LEGACY
                      else directory / model / (suite + ".json"))
            report = read(source)
            expected = {"revision": REV, "suite_sha256": digest(path), "adapter_sha256": hashes[i],
                        "system": SYSTEM, "sampling": "greedy", "threads": 2, "dtype": "torch.bfloat16",
                        "device": "cpu", "backend": "transformers"}
            if any(report["identity"].get(k) != v for k, v in expected.items()):
                raise ValueError(f"Identidad incompatible {source}")
            if [(r["id"], r["category"]) for r in report["results"]] != [(c["id"], c["category"]) for c in cases]:
                raise ValueError(f"Resultados incompletos {source}")
            correct = [r["id"] for r in report["results"] if r["passed"]]
            if len(correct) != report["passed"] or len(cases) != report["total"]:
                raise ValueError(f"Recuento incorrecto {source}")
            json_rows = [(c, r) for c, r in zip(cases, report["results"]) if c["check"] == "json"]
            def parses(text):
                try:
                    json.loads(text)
                    return True
                except ValueError:
                    return False
            profiles[model] = {
                "total": len(correct), "of": len(cases), "passed": correct,
                "by_category": {cat: sum(c["id"] in correct for c in cases if c["category"] == cat)
                                for cat in sorted({c["category"] for c in cases})},
                "json": {"cases": len(json_rows), "parseable_raw": sum(parses(r["answer"]) for c, r in json_rows),
                         "values_with_optional_fence": sum(json_scores(r["answer"], c["expect"])["values"] for c, r in json_rows)},
                "csv_contenido_y_comillas": sum(r["passed"] and csv_con_comillas_validas(r["answer"])
                                               for c, r in zip(cases, report["results"]) if c["check"] == "csv"),
                "at_token_limit": [r["id"] for c, r in zip(cases, report["results"]) if r["output_tokens"] == c["max_tokens"]]}
        for model in MODELS[1:]:
            current = set(profiles[model]["passed"])
            for baseline in ("original", "paso6", "paso12"):
                other = set(profiles[baseline]["passed"])
                profiles[model]["vs_" + baseline] = {"gains": sorted(current - other), "losses": sorted(other - current)}
        summary[suite] = profiles
    return summary


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path, default=D / "resultados", nargs="?")
    args = cli.parse_args()
    print(json.dumps(collect(args.directory), ensure_ascii=False, indent=2))
