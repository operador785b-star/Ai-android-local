"""Reúne las partes, verifica la pareja y publica una revisión reproducible por pregunta."""
import argparse
import hashlib
import json
import math
import re
import sys
from fractions import Fraction
from collections import Counter
from pathlib import Path

D=Path(__file__).resolve().parent
sys.path[:0]=[str(D.parent),str(D.parents[1]/"lfm3/fase3")]
from comparar import structured
from medir import equivalent, function, json_metrics, source

UNITS={
    "soles":{"sol","soles","s/"},"L/min":{"l/min","litros por minuto"},
    "combinaciones":{"combinación","combinaciones"},"días":{"día","dias","días"},
    "min":{"minutos","minuto","min"},"piso":{"piso","pisos"},
    "m²":{"m2","m²","metros cuadrados"},"m":{"m","metros","metro"},
    "1":[],"entradas":{"entrada","entradas"},"tarros":{"tarro","tarros"},
}
NUMBER=r"[+-]?(?:\d+\s*/\s*\d+|\d+(?:[.,]\d+)?)"
ADAPTER="495bc04d4646cb88987c7edc2c51a747c650d426e859b2123923ea7603a3896a"
MODEL_REV="b82e54bd609793562a75cbf9337970a93369eab5"
NAMES=("original","piloto")


def read(p):
    return json.loads(p.read_text())


def load(directory, cases, shards):
    result={name:{} for name in NAMES}
    common=None
    digest=hashlib.sha256((D/"casos.jsonl").read_bytes()).hexdigest()
    for part in range(shards):
        pair={}
        for name in NAMES:
            record=read(directory/str(part)/(name+".json"))
            answers=record.pop("cases")
            adapter=record.pop("adapter_sha256")
            record.pop("peak_rss_kib")
            assert record.pop("parte")==part
            assert record["partes"]==shards
            assert record["suite"]==digest and record["revision"]==MODEL_REV
            assert adapter==(ADAPTER if name=="piloto" else None)
            if common is None:
                common=record
            if common!=record:
                raise ValueError("Parámetros de inferencia diferentes")
            for case,answer in zip(cases[part::shards],answers,strict=True):
                if answer["id"]!=case["id"] or answer["limit"]!=case["max_tokens"]:
                    raise ValueError("Enunciado o presupuesto diferente")
                if not 0 < answer["tokens"] <= answer["limit"]:
                    raise ValueError("Recuento de tokens fuera de rango")
                result[name][case["id"]]=answer
            pair[name]=[r["prompt_tokens"] for r in answers]
        if pair["original"]!=pair["piloto"]:
            raise ValueError("Las longitudes de entrada difieren")
    return common,result


def answer_key(case, text):
    return case["id"]+"-"+hashlib.sha256(text.encode()).hexdigest()[:12]


def quantity(text, case):
    bare=text.strip().replace("\u2212","-").strip("* ")
    bare=re.sub(r"^(?:respuesta(?: final)?|resultado)\s*:\s*","",bare,flags=re.I).strip("* ")
    match=re.fullmatch(rf"({NUMBER})\s*([^\d.]*?)\s*\.?",bare)
    if match is None:
        return None
    unit=match[2].casefold().strip()
    target=case["unit"]
    if unit in UNITS.get(target,()):
        return match[1]
    if target in ("cm","m") and unit in ("mm","milímetros"):
        return str(Fraction(re.sub(r"\s+","",match[1]).replace(",", "."))/1000)+" m"
    if len(unit.split())>3 or any(c in unit for c in "!?;:"):
        return None
    return bare


def executable(answer, spec, preferred=None):
    blocks=re.findall(r"^\x60{3}(?:python|py|javascript|js|kotlin|kt)?[ \t]*\n(.*?)^\x60{3}[ \t]*$",answer,re.M|re.S)
    if preferred is not None:
        return function(blocks[preferred].strip(),spec)
    if len(set(blocks)) > 1:
        name=re.escape(spec["name"])
        declarations={b.strip() for b in blocks if re.search(rf"(?m)^\s*(?:def|fun|function|const|let)\s+{name}\b",b)}
        if len(declarations)==1:
            return function(declarations.pop(),spec)
        if declarations and re.search(r"(?i)(correcci[oó]n|versi[oó]n final)",answer):
            final=next(b.strip() for b in reversed(blocks) if b.strip() in declarations)
            return function(final,spec)
        return False
    return function(answer,spec)


def metric(case, row, reviews, missing, execute):
    answer=row["answer"].strip()
    mode=case["check"]
    metrics={}
    review=reviews.get(answer_key(case,row["answer"]))
    review_needed=False
    if mode=="quantity":
        q=quantity(answer,case)
        metrics["formato"]=q is not None
        if q is None:
            review_needed=True
        else:
            metrics["correcto"]=equivalent(q,case["expect"],case["unit"])
    elif mode=="function":
        clean=source(answer)
        metrics["formato"]=bool(re.fullmatch(r"\x60{3}\w*[ \t]*\n.*\n\x60{3}",answer,re.S) or
                                (clean==answer and re.match(r"^(?:def|fun|function|const|let)\s+",clean)))
        if execute:
            metrics["correcto"]=executable(answer,case["expect"],(review or {}).get("bloque"))
        review_needed=(execute and not metrics["correcto"]) or not row["eos"]
    elif mode=="json":
        scores=json_metrics(answer,case["expect"])
        metrics.update(correcto=scores["contenido"],formato=scores["sintaxis"])
    elif mode=="markdown":
        scores=structured(case,answer)
        text=re.sub(r"(?m)^(\s*\|)([^\n]+)$",lambda m:m[1]+m[2].casefold(),answer,count=1)
        lower_headers=structured(case,text)["contenido"]
        metrics.update(correcto=scores["contenido"] or lower_headers,formato=scores["directo"])
    elif mode=="literal":
        metrics["correcto"]=metrics["formato"]=answer==case["expect"]
    elif mode=="text":
        clean=answer.strip(" .!¡*").casefold()
        if clean==case["expect"].casefold():
            metrics.update(correcto=True,formato=(answer==case["expect"]))
        else:
            review_needed=True
            metrics["formato"]=False
    else:
        review_needed=True
    if review is not None:
        if mode=="quantity" and "valor" in review:
            metrics["correcto"]=bool(review["valor"] and equivalent(review["valor"],case["expect"],case["unit"]))
        if "correcto" in review and mode in ("text","review"):
            metrics["correcto"]=review["correcto"]
        if "formato" in review:
            metrics["formato"]=review["formato"]
        if "claridad" in review:
            metrics["claridad"]=review["claridad"]
        metrics["nota"]=review.get("nota")
    elif review_needed:
        missing[answer_key(case,row["answer"])]=dict(id=case["id"],tipo=case["check"],prompt=case["prompt"],
                                                    reference=case["expect"],eos=row["eos"],answer=row["answer"])
    evaluable=bool(row["eos"] or metrics.get("correcto") or (review and review.get("evaluable")))
    return dict(metrics,eos=row["eos"],evaluable=evaluable)


def summary(cases, records):
    categories=sorted({c["category"] for c in cases})
    overview={}
    for cat in categories:
        ids=[x["id"] for x in cases if x["category"]==cat]
        before,after=({i for i in ids if records[m][i].get("correcto")} for m in NAMES)
        gains,losses=sorted(after-before),sorted(before-after)
        n=len(gains)+len(losses)
        p=min(1,2*sum(math.comb(n,k) for k in range(min(len(gains),len(losses))+1))/2**n)
        overview[cat]=dict(n=len(ids),original=len(before),piloto=len(after),ganadas=gains,perdidas=losses,
                           delta_pp=round(100*(len(after)-len(before))/len(ids),2),p_signos=p,
                           secundarios={m:dict(Counter(k for i in ids for k,v in records[m][i].items()
                                         if v is True)) for m in NAMES})
    joint=sum(all(records[name][r["id"]]["evaluable"] for name in NAMES) for r in cases)
    return dict(categorias=overview,pares_evaluables=joint,total=len(cases),cumple_cobertura=joint>=math.ceil(len(cases)*.95))


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("resultados",type=Path)
    cli.add_argument("--hoja",action="store_true")
    cli.add_argument("--partes",type=int,default=8)
    args=cli.parse_args()
    cases=[json.loads(line) for line in (D/"casos.jsonl").read_text().splitlines()]
    metadata,rows=load(args.resultados,cases,args.partes)
    notes=read(D/"revision.json") if (D/"revision.json").exists() else {}
    missing={}
    scores={m:{c["id"]:metric(c,rows[m][c["id"]],notes,missing,True) for c in cases} for m in NAMES}
    if args.hoja:
        print(json.dumps(missing,ensure_ascii=False,indent=2,sort_keys=True))
        return
    if missing:
        raise ValueError(f"Faltan {len(missing)} revisiones de respuestas")
    print(json.dumps(dict(config=metadata,**summary(cases,scores),por_pregunta=scores),ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
