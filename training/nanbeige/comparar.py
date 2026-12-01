"""Separa capacidades y compara por pregunta la línea base y el piloto."""
import argparse
import csv
import hashlib
import io
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

D = Path(__file__).resolve().parent
sys.path[:0] = [str(D.parent/"lfm3/fase3"), str(D.parents[1]/"evaluation")]
from medir import equivalent, function, json_metrics
from run import verify

CSV_FIELD = r'(?:[^,"\r\n]*|"(?:[^"\r\n]|"")*")'
CSV_ROW = re.compile(CSV_FIELD + "(?:," + CSV_FIELD + ")*")


def structured(case, text):
    fence = re.fullmatch(r"\x60{3}(?:csv|markdown|md)?[ \t]*\n(.*?)\n\x60{3}",text,re.S|re.I)
    payload = fence[1] if fence else text
    if case["check"]=="csv":
        try:
            rows = list(csv.reader(io.StringIO(payload), strict=True))
        except csv.Error:
            return {"contenido":False,"directo":False}
        correct = rows==case["expect"] and all(CSV_ROW.fullmatch(line) for line in payload.splitlines())
    else:
        correct = verify(case,payload)
    return {"contenido":correct,"directo":correct and not fence}


def adjudicate(case, answer, review, sheet, run_code):
    category = case["category"]
    text = answer.strip()
    key = case["id"] + "-" + hashlib.sha256(answer.encode()).hexdigest()[:12]
    if category=="programacion":
        return {"ejecuta":function(text,case["expect"])} if run_code else {}
    if category=="json":
        return json_metrics(text,case["expect"])
    if category in ("markdown","csv"):
        return structured(case,text)
    if category=="instrucciones":
        return {"exacto":verify(case,text)}
    if category=="matematicas":
        if equivalent(text,case["expect"],case["unit"]):
            return {"resultado":True}
        if key in review:
            return {"resultado":equivalent(review[key],case["expect"],case["unit"])}
    elif key in review:
        if category=="espanol":
            codes = review[key]
            if codes not in ("00","01","10","11"):
                raise ValueError(key)
            return {"fluidez":codes[0]=="1","utilidad":codes[1]=="1"}
        if review[key] not in ("0","1"):
            raise ValueError(key)
        return {"contenido":review[key]=="1"}
    sheet[key]={"area":category,"pregunta":case["prompt"],"respuesta":answer}
    return {}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory",type=Path)
    cli.add_argument("--hoja",action="store_true")
    cli.add_argument("--suite", choices=["reserva","control"], default="reserva")
    args=cli.parse_args()
    raw = (D/(args.suite+".jsonl")).read_bytes()
    cases = [json.loads(line) for line in raw.splitlines()]
    suite = hashlib.sha256(raw).hexdigest()
    review_file=D/"revision.json"
    review=json.loads(review_file.read_text()) if review_file.exists() else {}
    results, sheet, totals = {},{},{}
    for state in ("baseline","pilot"):
        report_file=args.directory/(state+".json")
        if not report_file.exists():
            if state=="pilot":
                continue
            raise FileNotFoundError(report_file)
        report=json.loads(report_file.read_text())
        if report["suite"]!=suite:
            raise ValueError("Banco diferente")
        results[state]={}
        counts=defaultdict(lambda:[0,0])
        for case,row in zip(cases,report["cases"],strict=True):
            if case["id"]!=row["id"]:
                raise ValueError("Orden inesperado")
            values=adjudicate(case,row["answer"],review,sheet,not args.hoja)
            results[state][case["id"]]=values
            for label,good in values.items():
                count=counts[case["category"]+"."+label]
                count[0]+=int(good)
                count[1]+=1
        totals[state]=dict(counts)
    if args.hoja:
        print(json.dumps(sheet,ensure_ascii=False,indent=2,sort_keys=True))
        return
    if sheet:
        raise ValueError(f"Faltan {len(sheet)} juicios. Ejecuta con --hoja.")
    delta=[]
    if "pilot" in results:
        for case in cases:
            cid=case["id"]
            for metric,v in results["baseline"][cid].items():
                p=results["pilot"][cid][metric]
                if v!=p:
                    delta.append({"id":cid,"area":case["category"],"metrica":metric,"ganancia":p})
    print(json.dumps({"conteos":totals,"diferencias":delta,"por_pregunta":results},ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
