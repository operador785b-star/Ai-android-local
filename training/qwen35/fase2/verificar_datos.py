"""Verifica los ejemplos nuevos y comprueba la codificación del corpus propuesto."""
import argparse
import math
import operator
import re
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

from corpus_recuperacion import HERE, load
from datos import NAN, encode

sys.path.insert(0, str(NAN / "definitiva"))
from puntuar import equivalent, function, json_metrics, structured


def calculate(node):
    if not isinstance(node, list):
        return Fraction(str(node).replace(",", "."))
    command, *args = node
    values = [calculate(arg) for arg in args]
    operations = {"add": lambda *xs: sum(xs), "sub": operator.sub,
                  "mul": lambda *xs: math.prod(xs), "div": operator.truediv, "ceil": math.ceil}
    return operations[command](*values)


def literal(rule):
    op, *args = rule
    render = {
        "lineas": lambda *words: "\n".join(words),
        "union": lambda separator, words: separator.join(words),
        "filtro": lambda threshold, numbers, sep: sep.join(str(n) for n in numbers if n < threshold),
        "reversa": lambda sep, words: sep.join(w.lower() for w in reversed(words)),
        "copia": lambda word: word,
        "pares": lambda numbers, sep: sep.join(str(n) for n in numbers if n % 2 == 0),
    }
    logic = {"and": lambda a, b: a and b, "or": lambda a, b: a or b, "xor": operator.ne,
             "same": operator.eq, "implies": lambda a, b: not a or b,
             "mayoria": lambda votes, total: 2 * votes > total, "alcanza": operator.ge,
             "fuera": lambda n, lower, upper: not lower <= n <= upper}
    return render[op](*args) if op in render else "SÍ" if logic[op](*args) else "NO"


def verify(row):
    answer = row.get("answer", row.get("referencia_verificable"))
    kind = row["check"]
    expected = row["expect"]
    if kind == "quantity":
        result = calculate(row["calculo"])
        first = answer.split(". ", 1)[0]
        return result == calculate(expected) and equivalent(first, expected, row["unit"])
    if kind == "function":
        return function(answer, expected)
    if kind == "literal":
        return answer == expected == literal(row["regla"])
    if kind == "json":
        return all(json_metrics(answer, expected).values())
    if kind in {"csv", "markdown"}:
        return all(structured(row, answer).values())
    if kind == "text":
        return bool(row.get("fuente")) and answer == expected
    if kind == "review":
        return bool(expected) and (answer is None or len(re.findall(r"[.!?](?:\s|$)", answer)) == 2)
    raise ValueError(kind)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tokenizer", type=Path, help="Ruta local al tokenizer oficial fijado.")
    args = parser.parse_args()
    data = load()
    for split, split_rows in data.items():
        verified = Counter()
        for row in split_rows:
            if "source" in row:
                verified["repeticion_sin_cambios"] += 1
                continue
            if not verify(row):
                raise ValueError(f"Referencia incorrecta: {row['id']}")
            verified[row["check"]] += 1
        print(split, len(split_rows), dict(verified), flush=True)
    if args.tokenizer:
        from transformers import AutoTokenizer

        sys.path.insert(0, str(HERE.parent))
        from evaluar import SYSTEM

        tokenizer = AutoTokenizer.from_pretrained(args.tokenizer, local_files_only=True)
        for split in ("train", "validation"):
            maximum = max(len(encode(tokenizer, SYSTEM, row, 192)[0]) for row in data[split])
            print(f"{split}: secuencia máxima {maximum}/192 tokens", flush=True)


if __name__ == "__main__":
    main()
