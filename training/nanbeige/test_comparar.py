import unittest
from comparar import equivalent, structured


class Comparacion(unittest.TestCase):
    def test_equivalencias(self):
        self.assertTrue(equivalent("10 m/s","36","km/h"))
        self.assertTrue(equivalent("0,765 L","765","ml"))
        self.assertTrue(equivalent("22/48","11/24","1"))
        self.assertFalse(equivalent("36 m/s","36","km/h"))

    def test_csv(self):
        c={"check":"csv","expect":[["id","etiqueta"],["8",'dice "sí"']]}
        self.assertEqual(structured(c,'id,etiqueta\n8,dice "sí"'),{"contenido":False,"directo":False})
        csv='id,etiqueta\n8,"dice ""sí"""'
        self.assertEqual(structured(c,csv),{"contenido":True,"directo":True})
        fence="\x60\x60\x60"
        self.assertEqual(structured(c,fence+"csv\n"+csv+"\n"+fence),{"contenido":True,"directo":False})


if __name__=="__main__":
    unittest.main()
