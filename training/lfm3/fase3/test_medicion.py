import unittest
from medir import equivalent, function, json_metrics


class Medicion(unittest.TestCase):
    def test_escalas(self):
        for a,b,u in [("36.0","36","km/h"),("10 m/s","36","km/h"),("36000 m","36","km"),
                      ("10/24","5/12","1"),("0,75 l","750","ml"),("0,9 GB","900","MB"),("25%","1/4","1")]:
            self.assertTrue(equivalent(a,b,u),a)
        for a in ["36 m","36 m/s","falta 36 km/h","36/0","36 km/h o 30"]:
            self.assertFalse(equivalent(a,"36","km/h"),a)

    def test_json(self):
        self.assertEqual(json_metrics('{"a":true}',{"a":1}),{"sintaxis":True,"contenido":False})
        self.assertEqual(json_metrics('[]',{"a":1}),{"sintaxis":True,"contenido":False})
        self.assertEqual(json_metrics('{"a":1,"a":1}',{"a":1}),{"sintaxis":True,"contenido":False})
        self.assertEqual(json_metrics('\x60\x60\x60json\n{"a":1.0}\n\x60\x60\x60',{"a":1}),{"sintaxis":False,"contenido":True})
        self.assertFalse(json_metrics('NaN',0)["sintaxis"])

    def test_code(self):
        spec={"language":"javascript","name":"f","args":["a","b"],"tests":[[[2,1],1],[[4,4],0]]}
        self.assertFalse(function("function f(a,b){return a!==b;}",spec))
        self.assertTrue(function("const f = (x,y) => x - y;",spec))
        spec["language"]="python"
        self.assertFalse(function("def f(a,b):\nreturn a-b",spec))
        self.assertTrue(function("def f(x,y): return x-y",spec))
        spec["language"]="kotlin"
        self.assertTrue(function("fun f(x: Int,y: Int): Int { return x-y }",spec))


if __name__=="__main__":
    unittest.main()
