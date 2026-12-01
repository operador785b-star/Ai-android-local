"""Build anonymous Spanish answer sheets from comparable, completed reports."""
import argparse
import csv
import json
import random
from pathlib import Path
from compare import compare
from corpus import HERE, rows


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("directory", type=Path)
    cli.add_argument("reports", nargs="+", type=Path)
    args = cli.parse_args()
    cases = rows(HERE / "holdout.jsonl")
    shuffled = []
    reference = json.loads(args.reports[0].read_text())
    for path in args.reports:
        report = json.loads(path.read_text())
        compare(reference, report)
        for case, record in zip(cases, report["results"]):
            if case["category"] in {"matematicas", "conocimiento", "espanol", "incertidumbre"}:
                shuffled.append((path.name, case, record["answer"]))
    random.Random(816).shuffle(shuffled)
    args.directory.mkdir(parents=True, exist_ok=False)
    key = {}
    with (args.directory / "respuestas.csv").open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        writer.writerow(["id", "pregunta", "respuesta", "correccion_0_2", "claridad_0_2", "utilidad_0_2", "sin_invenciones_0_2"])
        for i, (source, case, answer) in enumerate(shuffled):
            writer.writerow([i, case["prompt"], answer, "", "", "", ""])
            key[i] = {"model": source, "case": case["id"]}
    (args.directory / "clave.json").write_text(json.dumps(key, indent=2) + "\n")


if __name__ == "__main__":
    main()
