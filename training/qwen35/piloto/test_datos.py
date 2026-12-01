import json
import sys
import unittest
from fractions import Fraction as F

from datos import HERE, ROOT, NAN, NEW, EXTRA, ARCHIVE, audit, normalize, rows

sys.path[:0]=[str(NAN/"definitiva")]
from puntuar import function, structured, json_metrics


def contract(spec, expr):
    name=spec["name"]
    args=", ".join(spec["args"])
    kotlin=", ".join(arg+": Int" for arg in spec["args"])
    return {"python":f"def {name}({args}):\n    return {expr}",
            "javascript":f"function {name}({args}) {{ return {expr}; }}",
            "kotlin":f"fun {name}({kotlin}): Int = {expr}"}[spec["language"]]


class Datos(unittest.TestCase):
    def test_particiones(self):
        corpus=audit()
        self.assertEqual({k:len(v) for k,v in corpus.items()},{"train":151,"validation":35})
        bank=rows(NEW)
        self.assertEqual(len(bank),25)
        self.assertEqual(len({r["id"] for r in bank}),25)
        keys={normalize(r["prompt"]) for r in bank}
        other=[ARCHIVE,NAN/"reserva.jsonl",NAN/"control.jsonl",NAN/"auditoria/casos.jsonl"]
        other+=sorted((ROOT/"evaluation").glob("*.jsonl"))
        self.assertFalse(keys & {normalize(r["prompt"]) for p in other for r in rows(p) if "prompt" in r})
        self.assertEqual(len(keys),25)

    def test_matematicas(self):
        added=[F(144,10)+F(650,1000)-F(21,10), F(2260-2000,2000)*100, 5*37-142+12,
               F(1200,360),1-F(2,9)-F(1,3), F(175,100)*60*4-30,6*F(5,2)-F(1800,1000),
               F(10*3,5),72-72//8+5,F(1240-180+250,1000),2*25+3*F(60,100)*25]
        held=[F(180,9)*F(80,100),F(80-64,64)*100,90*(1-F(2,5))*(1-F(1,3)),
              850+1450-275,F(180,1+F(20,100)),F(196,14)*(14-2),F(450,15)*F(36,10),F(5,6)-F(3,10)]
        self.assertEqual([F(r["oracle"]["quantity"].replace(",",".")) for r in rows(EXTRA)
                          if "quantity" in r["oracle"]],added)
        self.assertEqual([F(r["expect"]) for r in rows(NEW) if r["check"]=="quantity"],held)

    def test_programas_y_formatos(self):
        for row in rows(EXTRA):
            oracle=row["oracle"]
            with self.subTest(row=row["id"]):
                if "function" in oracle:
                    self.assertTrue(function(row["answer"],oracle["function"]))
                for kind in ("markdown","csv"):
                    if kind in oracle:
                        self.assertTrue(all(structured(dict(check=kind,expect=oracle[kind]),row["answer"]).values()))
                if "json" in oracle:
                    self.assertTrue(all(json_metrics(row["answer"],oracle["json"]).values()))
                if "literal" in oracle:
                    self.assertEqual(row["answer"],oracle["literal"])
        expected=["8*a-b","a+b-4","b-a+5","12*a-b","(a+b)*5","b-a-3"]
        for row,expr in zip((r for r in rows(NEW) if r["check"]=="function"),expected,strict=True):
            self.assertTrue(function(contract(row["expect"],expr),row["expect"]),row["id"])
            self.assertFalse(function(contract(row["expect"],"999"),row["expect"]),row["id"])


if __name__=="__main__":
    unittest.main()
