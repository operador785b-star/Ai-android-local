import sys
import unittest
from fractions import Fraction
from datos import D3, FILES, ROOT, dataset, rows
from medir import equivalent, function, json_metrics
sys.path.insert(0,str(ROOT/"evaluation"))
from run import verify


class Oraculos(unittest.TestCase):
    def test_foco(self):
        values=[(18*250*Fraction(4,5)/1000,"kg"), (8*15-12,"l"),(1-Fraction(3,5),"1"),
                (72/Fraction(6,5),"euros"), (Fraction(240,100)/12,"m/s"),(200-2*15,"cm"), (48-(48*3//4-11),"1")]
        numeric=[r for r in rows(FILES[0]) if "valor" in r]
        for (n,u),r in zip(values,numeric,strict=True):
            self.assertTrue(equivalent(r["valor"],str(n),u),r["family"])
        for r in rows(FILES[0]):
            if "spec" in r:
                self.assertTrue(function(r["answer"],r["spec"]),r["family"])
            if "objeto" in r:
                self.assertTrue(all(json_metrics(r["answer"],r["objeto"]).values()))
            if "tabla" in r:
                self.assertTrue(verify({"check":"markdown","expect":r["tabla"]},r["answer"]))

    def test_reserva(self):
        cases=rows(D3/"reserva.jsonl")
        math=[r for r in cases if r["category"]=="matematicas"]
        expected=[1500*6//10,Fraction(750,5)*60/1000,1-Fraction(3,8)-Fraction(1,6),
                  8*2+24,850-120+35,14*5+9]
        for c,n in zip(math,expected,strict=True):
            self.assertTrue(equivalent(c["expect"],str(n),c["unit"]))
        refs=["function desnivel(inicio, fin){return fin-inicio;}","function desnivel(fin, inicio){return fin-inicio;}",
              "function desnivel(inicio, fin){return fin-inicio;}","def cuantos(a,b): return b-a+1",
              "fun sobrante(n: Int,lote: Int): Int = n % lote"]
        for c,r in zip((c for c in cases if c["check"]=="function"),refs,strict=True):
            self.assertTrue(function(r,c["expect"]),c["id"])

    def test_mezcla(self):
        a,_=dataset("C")
        for v in "DF":
            self.assertEqual(a,dataset(v)[0])
        self.assertEqual(len({r["prompt"] for r in a}&{r["prompt"] for r in dataset("E")[0]}),18)


if __name__=="__main__":
    unittest.main()
