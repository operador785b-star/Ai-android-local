"""Revisa la función entregada incluso cuando la respuesta incluye explicaciones."""
import argparse
import ast
import json
import re
import subprocess
import tempfile
from pathlib import Path

from comparar import D, HERE, LEGACY, MODELS, SUITES, read, rows
from functions_es import function_passes


def extracted(answer):
    blocks = re.findall(r"^\x60\x60\x60(?:python|py|javascript|js|kotlin|kt)?[ \t]*\n(.*?)^\x60\x60\x60[ \t]*$", answer, re.M | re.S)
    if not blocks:
        return answer.strip()
    return blocks[0].strip() if len(set(blocks)) == 1 else ""


def executes(answer, spec):
    code = extracted(answer)
    if spec["language"] == "javascript":
        return function_passes(code, spec)
    if spec["language"] == "python":
        try:
            tree = ast.parse(code)
        except SyntaxError:
            return False
        if not tree.body or len(tree.body) > 2:
            return False
        # Only allow complete scalar functions accepted by the project's arithmetic validator.
        for node in tree.body:
            if not isinstance(node, ast.FunctionDef) or node.decorator_list or not function_passes(ast.unparse(node), spec):
                return False
        namespace = {"__builtins__": {}}
        exec(compile(tree, "<funcion-verificada>", "exec"), namespace)
        fn = namespace[spec["name"]]
        results = [(fn(*args), y) for args, y in spec["tests"]]
        return all(type(x) is type(y) and x == y for x, y in results)
    if function_passes(code, spec):
        return True
    block = re.fullmatch(r"(fun\s+[\w]+\s*\([^)]*\)\s*:\s*Int)\s*\{\s*return\s+([^;{}\n]+);?\s*\}", code)
    if not block or not function_passes(block[1] + " = " + block[2], spec):
        return False
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "Runner.kt"
        calls = [f'println({spec["name"]}({", ".join(map(str, args))}))' for args, y in spec["tests"]]
        src.write_text(code + "\nfun main() {\n" + "\n".join(calls) + "\n}\n")
        subprocess.run(["kotlinc", str(src), "-d", tmp], check=True, capture_output=True, timeout=45)
        result = subprocess.run(["kotlin", "-cp", tmp, "RunnerKt"], check=True, capture_output=True, text=True, timeout=10)
        return result.stdout.splitlines() == [str(y) for args, y in spec["tests"]]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--model", nargs="+", choices=MODELS, default=MODELS)
    args = cli.parse_args()
    out = {}
    for suite in ("historico", "nuevas"):
        cases = rows(SUITES[suite])
        out[suite] = {}
        for model in args.model:
            i = MODELS.index(model)
            source = (HERE / "reports" / (LEGACY[suite][i] + ".json") if suite in LEGACY and i < 3
                      else D / "resultados" / model / (suite + ".json"))
            scores = {}
            for c, r in zip(cases, read(source)["results"], strict=True):
                if c["check"] == "function":
                    scores[c["id"]] = {"criterio_original": r["passed"],
                                        "ejecuta": executes(r["answer"], c["expect"])}
            out[suite][model] = scores
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
