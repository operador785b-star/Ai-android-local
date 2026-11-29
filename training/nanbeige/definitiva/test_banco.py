import json
import sys
import unittest
from collections import Counter
from fractions import Fraction as F
from itertools import permutations, product
from pathlib import Path
from statistics import median

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/"auditoria"))
sys.path.insert(0,str(D.parents[1]/"lfm3/fase3"))
from corpus_propuesto import normalize
from medir import function


class Banco(unittest.TestCase):
    def setUp(self):
        self.cases=[json.loads(line) for line in (D/"casos.jsonl").read_text().splitlines()]

    def test_independencia(self):
        self.assertEqual(len(self.cases),64)
        corp=[json.loads(line) for line in (D.parent/"auditoria/corpus-propuesto.jsonl").read_text().splitlines()]
        self.assertEqual(Counter(c["split"] for c in corp),{"train":126,"validation":26})
        prior=[D.parent/name for name in ("reserva.jsonl","control.jsonl","auditoria/casos.jsonl")]
        held=corp+[json.loads(line) for path in prior for line in path.read_text().splitlines()]
        text={normalize(c["prompt"]) for c in self.cases}
        self.assertEqual(len(text),64)
        self.assertEqual(len({c["id"] for c in self.cases}),64)
        self.assertFalse(text.intersection(normalize(c["prompt"]) for c in held))

    def test_oraculos_matematicos(self):
        values=[
            F(84)*F(5,4)*F(4,5),F(240)*F(15,100)+F(160)*F(5,100), F(96,8)-5,
            sum(i%5>=2 and (i//5*3+i%5-2)%3!=0 for i in range(75)),
            F(45,3)*18/10,F(45-30,30)*100,100-3*14-2*9,275%40,
            F(45,10)*2-2*F(1,2)**2,-3+8-4+2,median(sorted((3,7,11,13,18))[:-1]),
            F(4,100)*250+F(6,100)*150,F(7,8)-F(1,6),F(8*6,12),F(900-120,6),
            F(1800,6)*4,F(132,54+78)*60,len({(a,b) for a in range(12) for b in range(7)})-5,
            (5*800)//250,F(36,1-F(80,100))-36,
        ]
        self.assertEqual([F(c["expect"]) for c in self.cases if c["check"]=="quantity"],values)

    def test_oraculos_logicos(self):
        assignments = list(product((False,True),repeat=2))
        self.assertTrue(any(not azul and cajon for azul,cajon in assignments if not azul or cajon))
        orders = [x for x in permutations(("Leo","Sara","Tania"))
                  if x.index("Leo") < x.index("Sara") < x.index("Tania")]
        self.assertEqual({x[1] for x in orders},{"Sara"})
        self.assertFalse(any(bool(moneda) != bool(moneda and True) for moneda in (False,True)))
        self.assertEqual(4-len({0,1,2}),1)
        states=list(product((False,True),repeat=3))
        self.assertFalse(any(fr and correo for fr,verde,correo in states if (not fr or verde) and (not verde or not correo)))
        self.assertEqual({x[0] for x in permutations("ABC") if x.index("A")>x.index("B")>x.index("C")},{"C"})
        self.assertIn((False,True,False), [x for x in states if sum(x)==1])
        self.assertFalse(any(roto and not retirado for roto,retirado in assignments if not roto or retirado))

    def test_oraculos_de_codigo(self):
        expressions=[
            "b-a","a+5*b","100*a+b","2*a-3*b","(a+b)%7","a*b-5",
            "2*(a+b)","a*(b-1)","3600*a+b","a+b+2","3*a-b","(a+2*b)%9",
            "a+b+22","a*(b+1)","60*a*b","a-b+2","a*a-b","3*a-b",
        ]
        for c,expr in zip((x for x in self.cases if x["check"]=="function"),expressions,strict=True):
            spec=c["expect"]
            n=spec["name"]
            good={
                "python": f"def {n}(a,b): return {expr}",
                "javascript": f"function {n}(a,b) {{ return {expr}; }}",
                "kotlin":f"fun {n}(a: Int,b: Int): Int = {expr}",
            }[spec["language"]]
            with self.subTest(case=c["id"]):
                self.assertTrue(function(good,spec))
                self.assertFalse(function(good.replace(expr,"999"),spec))


if __name__=="__main__":
    unittest.main()
