import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import evaluar_colab as runner
import evaluar_recuperacion as evaluator
from corpus_recuperacion import HERE, load


class SelectionTests(unittest.TestCase):
    def test_literal(self):
        target = "Z9::b7"
        self.assertTrue(evaluator.compare_literal(target, target, True)["correcto"])
        for tail, code in [(" ", "U+0020"), ("\n", "U+000A"), ("\u200b", "U+200B"), (".", "U+002E")]:
            with self.subTest(tail=ascii(tail)):
                diff = evaluator.compare_literal(target + tail, target, True)["diferencia_literal"]
                self.assertEqual((diff["indice"], diff["punto_esperado"], diff["punto_recibido"]),
                                 (len(target), "FIN", code))

    def test_training_gate(self):
        for pending, chosen, expected_training in [(True, None, False), (False, "paso-008", False),
                                                   (False, None, True)]:
            with self.subTest(pending=pending, chosen=chosen), tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                trained = []
                reserve = []

                def command(argv, **kwargs):
                    if Path(argv[1]).name == "entrenar.py":
                        trained.append(argv)
                        folder = Path(argv[2])
                        (folder / "paso-006").mkdir(parents=True)
                        (folder / "final.json").write_text("{}")
                        return
                    action, bank, directory = argv[2:5]
                    destination = Path(directory)
                    destination.mkdir(parents=True, exist_ok=True)
                    if action == "inferir":
                        if bank == "holdout":
                            reserve.append(bank)
                        for name in ("original", "paso-008", "paso-024", "paso-038"):
                            (destination / f"respuestas-{name}.json").write_text('{"cases":[]}')
                        return
                    (destination / "hoja.json").write_text(json.dumps({"falta": True} if pending else {}))
                    categories = {k: {"piloto": 1} for k in ("matematicas", "programacion")}
                    variant = dict(adaptador="fixture", comparacion=dict(regresiones_protegidas=[], categorias=categories))
                    (destination / "seleccion.json").write_text(json.dumps(dict(elegido=chosen,
                         variantes={k: variant for k in ("paso-008", "paso-024", "paso-038")})))

                with patch.object(runner, "read_checkpoint"), patch.object(runner, "prepare"), \
                     patch.object(runner, "setup_verifiers"), patch.object(runner.subprocess, "run", side_effect=command):
                    runner.run(work, work, segunda_generacion=True)
                self.assertEqual(len(trained), int(expected_training))
                if trained:
                    self.assertIn("--recuperacion", trained[0])
                    self.assertIn("--perfil-t4-verificado", trained[0])
                self.assertEqual(len(reserve), int(chosen is not None))

    def test_archive_and_join(self):
        control = json.loads((HERE / "control-parcial-linux.json").read_text())
        adapters = {k: (None, v) for k, v in control["adaptadores"].items() if v is not None}
        self.assertEqual(evaluator.previous_control(adapters), control)
        cases = load()["validation"]
        fresh = [c for c in cases if c["id"] not in control["respuestas"]["original"]]
        self.assertEqual(len(fresh), 21)
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            for label, sha in control["adaptadores"].items():
                rows = [dict(id=c["id"], limit=c["max_tokens"], tokens=1, prompt_tokens=1,
                             answer=c["answer"], eos=True) for c in fresh]
                data = dict(control["entorno"], cases=rows, adapter_sha256=sha, peak_rss_kib=1)
                (folder / f"respuestas-{label}.json").write_text(json.dumps(data))
            args = SimpleNamespace(banco="validation", resultados=folder, checkpoint=["fixture"],
                                   reusar_control=True, candidato=[], revision=None)
            with patch.object(evaluator, "checkpoints", return_value=adapters), patch.object(evaluator, "check_compilers"), patch.object(evaluator, "score", return_value=dict(correcto=True, evaluable=True, formato=True)):
                evaluator.grade(args, cases)
            report = json.loads((folder / "seleccion.json").read_text())
            self.assertIsNone(report["elegido"])
            self.assertEqual(len(report["original"]), 30)
            self.assertEqual(len(report["control_linux"]["ids"]), 9)
            self.assertEqual(len(report["variantes"]), 3)
            for variant in report["variantes"].values():
                self.assertEqual(len(variant["puntuaciones"]), 30)


if __name__ == "__main__":
    unittest.main()
