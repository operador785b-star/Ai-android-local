import unittest
from puntuar import metric, summary


class Puntuacion(unittest.TestCase):
    def test_quantity_format_and_correctness(self):
        c=dict(id="m-u",check="quantity",expect="27",unit="cm")
        self.assertTrue(metric(c,dict(answer="270 mm",eos=True),{}, {},True)["formato"])
        self.assertTrue(metric(c,dict(answer="0,27 m",eos=True),{}, {},True)["correcto"])
        r=metric(c,dict(answer="46 cm",eos=True),{}, {},True)
        self.assertFalse(r["correcto"])
        self.assertTrue(r["formato"])

    def test_json_content_and_format(self):
        c=dict(id="j-u",check="json",expect={"id":"004"})
        r=metric(c,dict(answer='\x60\x60\x60json\n{"id":"004"}\n\x60\x60\x60',eos=True),{}, {}, True)
        self.assertTrue(r["correcto"])
        self.assertFalse(r["formato"])

    def test_paired_counts(self):
        cases=[dict(id=str(i),category="matematicas") for i in range(64)]
        base={r["id"]:dict(evaluable=True,correcto=False) for r in cases}
        pilot={r["id"]:dict(evaluable=int(r["id"])>=3,correcto=int(r["id"])>=58) for r in cases}
        result=summary(cases,dict(original=base,piloto=pilot))
        self.assertEqual(result["pares_evaluables"],61)
        self.assertTrue(result["cumple_cobertura"])
        self.assertEqual(result["categorias"]["matematicas"]["p_signos"],.03125)


if __name__=="__main__":
    unittest.main()
