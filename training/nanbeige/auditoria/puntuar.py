"""Puntúa solo el banco de auditoría y comprueba que la pareja comparta condiciones."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from functools import lru_cache
from collections import Counter
from pathlib import Path

D = Path(__file__).resolve().parent
sys.path.insert(0,str(D.parents[1]/"lfm3/fase3"))
from medir import equivalent, function, source

FIELDS = ("revision","suite","system","backend","transformers","torch","peft","sampling","use_cache",
          "enable_thinking","preserve_thinking","eos","pad","device","dtype","threads")


def read(path):
    return json.loads(path.read_text())


def key(case, text):
    return case["id"]+"-"+hashlib.sha256(text.encode()).hexdigest()[:12]


def first_quantity(answer):
    first=answer.strip().partition("\n")[0].strip("* ")
    return re.sub(r"^(?:respuesta final|respuesta|resultado)\s*:\s*","",first,flags=re.I).strip("* ")


@lru_cache(maxsize=8)
def kotlin_sobrante(code, tests):
    """Compila el bloque con las dos validaciones y el retorno aritmético revisados."""
    guard = r'\s*require\((?:lote > 0|n >= 0)\)\s*\{\s*"[^"\\$\n]+"\s*\}'
    allowed = r'fun sobrante\(n: Int, lote: Int\): Int\s*\{' + guard + guard + r'\s*return n % lote\s*\}'
    if not re.fullmatch(allowed,code):
        return False
    vectors=json.loads(tests)
    calls="\n".join(f"println(sobrante({n}, {lote}))" for (n,lote),_ in vectors)
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"Comprobar.kt"
        path.write_text(code+"\nfun main() {\n"+calls+"\n}\n")
        subprocess.run(["kotlinc",str(path),"-d",tmp],check=True,timeout=45,capture_output=True)
        result=subprocess.check_output(["kotlin","-cp",tmp,"ComprobarKt"],text=True,timeout=10)
    return result.splitlines()==[str(expected) for _,expected in vectors]


def score(report, cases, notes, sheet, run_code):
    items = {}
    for case, result in zip(cases,report["cases"],strict=True):
        case_id=case["id"]
        limit=case["max_tokens"]
        if result["id"]!=case_id or result["limit"]!=limit or not 0<result["tokens"]<=limit:
            raise ValueError(case_id)
        answer=result["answer"].strip()
        item={"eos":result["eos"],"al_limite":result["tokens"]==limit and not result["eos"]}
        entries=notes.get(key(case,result["answer"]))
        if entries is None:
            sheet[key(case,result["answer"])]=dict(case=case_id,answer=result["answer"],eos=result["eos"])
            entries={}
        if case["category"]=="matematicas":
            qty=entries.get("valor")
            item["resultado"]=bool(qty and equivalent(qty,case["expect"],case["unit"]))
            item["resultado_primero"]=equivalent(first_quantity(answer),case["expect"],case["unit"])
        elif run_code:
            clean=source(answer)
            spec=case["expect"]
            item["funcion_ejecutable"]=function(answer,spec) or (
                case_id=="kt-lotes" and kotlin_sobrante(clean,json.dumps(spec["tests"])))
            item["solo_codigo"]=bool(item["funcion_ejecutable"] and (
                clean==answer or re.fullmatch(r"\x60{3}\w+[ \t]*\n.*\n\x60{3}",answer,re.S)))
            if case["expect"]["language"]=="kotlin":
                item["cuerpo_expresion"]=bool(re.match(r"fun\s+\w+\([^)]*\)\s*(?::\s*Int\s*)?=",clean))
        item["revision"]=entries.get("nota")
        items[case_id]=item
    return items


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path)
    parser.add_argument("--hoja",action="store_true")
    args=parser.parse_args()
    bank=D/"casos.jsonl"
    cases=[json.loads(line) for line in bank.read_text().splitlines()]
    labels=D/"revision.json"
    notes=read(labels) if labels.exists() else {}
    reports={name:read(args.directory/(name+".json")) for name in ("original","piloto")}
    base, pilot=reports.values()
    if (any(base[k]!=pilot[k] for k in FIELDS)
        or base["suite"]!=hashlib.sha256(bank.read_bytes()).hexdigest()
        or base["adapter_sha256"] is not None
        or pilot["adapter_sha256"]!="495bc04d4646cb88987c7edc2c51a747c650d426e859b2123923ea7603a3896a"):
        raise ValueError("Condiciones de comparación distintas")
    if [r["prompt_tokens"] for r in base["cases"]]!=[r["prompt_tokens"] for r in pilot["cases"]]:
        raise ValueError("Longitudes de entrada distintas")
    sheet={}
    metrics={name:score(report,cases,notes,sheet,not args.hoja) for name,report in reports.items()}
    if args.hoja:
        print(json.dumps(sheet,ensure_ascii=False,indent=2,sort_keys=True))
        return
    if sheet:
        raise ValueError("Faltan revisiones de respuestas. Genera la hoja.")
    counts={name:dict(Counter(label for item in items.values() for label,value in item.items() if value is True))
            for name,items in metrics.items()}
    print(json.dumps(dict(conteos=counts,por_pregunta=metrics),ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
