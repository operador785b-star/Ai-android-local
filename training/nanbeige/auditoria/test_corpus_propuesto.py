"""Ejecuta exclusivamente los programas de referencia de este repositorio."""
import csv
import io
import json
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from corpus_propuesto import D, ROOT, check_split, rows
sys.path.insert(0, str(ROOT/"evaluation"))
from run import verify


class Corpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=rows()

    def test_partitions_and_checked_in_copy(self):
        check_split(self.data)
        self.assertEqual(self.data,[json.loads(line) for line in (D/"corpus-propuesto.jsonl").read_text().splitlines()])
        self.assertEqual(Counter(r["split"] for r in self.data),{"train":126,"validation":26})
        self.assertEqual(len({r["id"] for r in self.data}),len(self.data))

    def test_math_anchors(self):
        expected={
            "inventario":["85","78","69","58","45","30"],
            "recargo":["168","220","276","336","400","468"],
            "superficie":["114","131","148","165","182","199"],
            "porcion":["30","80","150","240","350","480"],
            "distancia":["36/5","12","18","126/5","168/5","216/5"],
            "media-ponderada":["18","19","20","21","22","23"],
            "lotes-completos":["6","5","5","4","6","6"],
            "visitas":["29","30","32","33","34","36"],
            "ritmo-inverso":["9/2","6","15/2"],
            "dos-descuentos":["13","16","19"],
            "perimetro":["600","750","900"],
            "archivo-fracciones":["3/7","4/7","5/7"],
        }
        for r in self.data:
            if r["category"]=="matematicas":
                val=expected[r["family"]].pop(0)
                self.assertEqual(val,r["oracle"]["quantity"],r["id"])
                self.assertTrue(r["answer"].startswith(val + (" " if r["oracle"]["unit"] else ".")))
        self.assertTrue(all(not values for values in expected.values()))

    def test_formats(self):
        for r in self.data:
            oracle=r["oracle"]
            if "json" in oracle:
                self.assertEqual(json.loads(r["answer"]), oracle["json"])
            if "csv" in oracle:
                self.assertEqual(list(csv.reader(io.StringIO(r["answer"]),strict=True)),oracle["csv"])
            if "markdown" in oracle:
                self.assertTrue(verify(dict(check="markdown",expect=oracle["markdown"]),r["answer"]))
            if r["category"]=="instrucciones":
                values=r["answer"].split("|")
                self.assertEqual(values,[str(n) for n in sorted(map(int,values),reverse=True)])

    def test_reference_programs(self):
        functions={}
        for r in self.data:
            spec=r["oracle"].get("function") or r["oracle"].get("program")
            if spec:
                functions.setdefault(spec["language"],[]).append((r["answer"],spec))
        expected_size={"python":16,"javascript":16,"kotlin":16}
        self.assertEqual({lang:len(programs) for lang,programs in functions.items()},expected_size)
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            for lang, programs in functions.items():
                source="\n\n".join(answer for answer,spec in programs)
                calls=[]
                expected=[]
                for _,spec in programs:
                    for vector,value in spec["tests"]:
                        if lang=="kotlin" and spec["name"] in ("contarCambios","rachaAscendente"):
                            args="listOf("+", ".join(map(str,vector))+")"
                        elif spec["name"] not in (
                            "contarCambios","rachaAscendente","sumar_negativos","sin_repetidos","cantidadBalance","ventanasCompletas"):
                            args=", ".join(map(str,vector))
                        else:
                            args=json.dumps(vector)
                        calls.append(f"{spec['name']}({args})")
                        expected.append(value)
                if lang=="python":
                    f=folder/"funciones.py"
                    f.write_text("import json\n"+source+"\nprint(json.dumps(["+",".join(calls)+"]))\n")
                    output=subprocess.check_output([sys.executable,"-I",str(f)],text=True,timeout=10)
                    self.assertEqual(json.loads(output),expected)
                elif lang=="javascript":
                    f=folder/"funciones.js"
                    f.write_text(source+"\nconsole.log(JSON.stringify(["+",".join(calls)+"]));\n")
                    output=subprocess.check_output(["node",str(f)],text=True,timeout=10)
                    self.assertEqual(json.loads(output),expected)
                else:
                    f=folder/"Functions.kt"
                    f.write_text(source+"\nfun main() {\n"+"\n".join(f"println({c})" for c in calls)+"\n}\n")
                    subprocess.run(["kotlinc",str(f),"-d",tmp],check=True,timeout=45)
                    output=subprocess.check_output(["kotlin","-cp",tmp,"FunctionsKt"],text=True,timeout=10)
                    self.assertEqual(output.splitlines(),list(map(str,expected)))


if __name__=="__main__":
    unittest.main()
