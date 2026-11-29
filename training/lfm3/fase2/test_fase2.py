"""Controles del corpus y los oráculos. Usa CPython, Node y kotlinc en PATH."""
import hashlib
import json
import re
import sys
import unittest
from fractions import Fraction
from pathlib import Path
from statistics import median

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent))
sys.path.insert(0, str(D.parents[2] / "evaluation"))
from corpus import HERE, key, rows, splits
from run import verify
from comparar import csv_con_comillas_validas
from ejecutables import executes


class PhaseTwoTests(unittest.TestCase):
    def test_partitions(self):
        extra = rows(D / "datos.jsonl")
        old = splits()
        held = old["validation"] + rows(HERE / "holdout.jsonl") + rows(HERE / "transferencia-es.jsonl") + rows(D / "nuevas.jsonl")
        for path in (D.parents[2] / "evaluation").glob("*.jsonl"):
            held.extend(row for row in rows(path) if "prompt" in row)
        train = extra + old["train"]
        self.assertEqual((len(train), len(extra), len(old["validation"])), (51, 28, 6))
        self.assertEqual(len({key(r["prompt"]) for r in train}), len(train))
        self.assertTrue({key(r["prompt"]) for r in train}.isdisjoint(key(r["prompt"]) for r in held))
        self.assertTrue({r["family"] for r in train}.isdisjoint(r.get("family") for r in held))
        for name, sha in json.loads((D / "ensayo.json").read_text()).items():
            if name.endswith("_sha256"):
                self.assertEqual(hashlib.sha256((D / (name[:-7] + ".jsonl")).read_bytes()).hexdigest(), sha)

    def test_training_math(self):
        expected = [240 * 3 // 4 - 28, (100-80) * 100 // 80, 65-12, 800 * 85 // 100,
                    2400-6*150, divmod(9*24-16,10)[0], 14*18-87+9, 12*15,
                    160//8, 7*4-sum([6,8,5]), len(range(0,91,15)), 1200//2]
        numeric = [r for r in rows(D / "datos.jsonl") if r["category"] == "matematicas"]
        self.assertEqual([r["resultado"] for r in numeric], expected)
        for row in numeric:
            self.assertEqual(int(re.findall(r"\d+", row["answer"])[-1]), row["resultado"])

    def test_code_and_structured_gold(self):
        for row in rows(D / "datos.jsonl"):
            if "spec" in row or "parsed" in row:
                case = {"check": "function" if "spec" in row else row["category"],
                        "expect": row.get("spec", row.get("parsed"))}
                with self.subTest(row=row["family"]):
                    self.assertTrue(verify(case, row["answer"]))

    def test_csv_escapado(self):
        self.assertFalse(csv_con_comillas_validas('id,etiqueta\n8,dice "sí"'))
        self.assertTrue(csv_con_comillas_validas('id,etiqueta\n8,"dice ""sí"""'))

    def test_python_completo(self):
        spec = {"language":"python","args":["x"],"name":"suma","tests":[[[3],4],[[-1],0]]}
        self.assertTrue(executes("Aquí está.\n```python\ndef suma(x):\n    return x + 1\n```", spec))
        self.assertFalse(executes("def suma(x):\nreturn x + 1", spec))
        self.assertFalse(executes("def suma(x): return x - 1", spec))
        self.assertFalse(executes("def suma(x): return x + 1\nprint(1)", spec))

    def test_independent_keys(self):
        data = rows(D / "nuevas.jsonl")
        self.assertEqual(len({r["id"] for r in data}), 21)
        vals = {r["id"]: r["expect"] for r in data}
        minutes = (23*60 + 48 + 37 + 9) % (24*60)
        derived = dict(mapa=3*500//100, mezcla=200//10, reloj=f"{minutes//60:02}:{minutes%60:02}",
                       baldosas=(300//50)*(200//50), mediana=median([161,150,172,163,153]),
                       votos=(160-10)*40//100, fracciones=1-Fraction(1,3)-Fraction(1,4),
                       peaje=28-2*Fraction(7,2)+4,
                       cajas=next(c for c in "ABC" if (c=="B")+(c!="C")==1))
        for case_id, value in derived.items():
            self.assertEqual(vals[case_id], str(value))


if __name__ == "__main__":
    unittest.main()
