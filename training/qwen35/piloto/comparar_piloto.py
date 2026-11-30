"""Aplica el verificador congelado a ambos bancos y lista ganancias y regresiones."""
import argparse
import json
import sys
from pathlib import Path

from datos import HERE, NAN, NEW, ARCHIVE, rows

sys.path.insert(0,str(NAN/"definitiva"))
from puntuar import metric, read, structured, summary

sys.path.insert(0,str(HERE.parent))
from evaluar import digest


def score(case,answer,notes,missing):
    if case["check"]=="csv":
        values=structured(case,answer["answer"].strip())
        return dict(correcto=values["contenido"],formato=values["directo"],evaluable=answer["eos"] or
                    values["contenido"],eos=answer["eos"])
    return metric(case,answer,notes,missing,True)


def decision(total, per_suite, combined, all_cases):
    cats=total["categorias"]
    primary=("matematicas","programacion")
    historical=per_suite["historico"]["categorias"]
    fresh=per_suite["nuevo"]["categorias"]
    gains=(all(cats[k]["delta_pp"]>=8 for k in primary) and
           all(historical[k]["delta_pp"]>=0 and fresh[k]["delta_pp"]>0 for k in primary))
    vulnerable={"programacion","conocimiento","json","tablas","csv","espanol","instrucciones"}
    retention=[]
    for row in all_cases:
        before,after=[combined[m][row["id"]] for m in ("original","piloto")]
        if row["category"] in vulnerable and before.get("correcto") and not after.get("correcto"):
            retention.append({"id":row["id"],"metrica":"contenido"})
        if row["check"] in ("function","json","markdown","csv") and before.get("formato") and not after.get("formato"):
            retention.append({"id":row["id"],"metrica":"formato"})
    passes=all(v["cumple_cobertura"] for v in per_suite.values()) and gains and not retention
    return passes,retention


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("resultados",type=Path)
    cli.add_argument("--revision",type=Path)
    cli.add_argument("--hoja",action="store_true")
    args=cli.parse_args()
    notes=read(NAN/"definitiva/revision.json") | read(HERE.parent/"revision.json")
    if args.revision:
        notes.update(read(args.revision))
    missing={}
    combined={}
    per_suite={}
    all_cases=[]
    adapter=None
    for label,path in (("historico",ARCHIVE),("nuevo",NEW)):
        cases=rows(path)
        all_cases.extend(cases)
        scores={}
        references={}
        for model in ("original","piloto"):
            report=read(args.resultados/f"{label}-{model}.json")
            test=report.pop("cases")
            report.pop("peak_rss_kib")
            sha=report.pop("adapter_sha256")
            if report["suite"]!=digest(path) or (sha is None)!=(model=="original"):
                raise ValueError("Informe o modelo inesperado")
            if model=="piloto":
                if adapter and sha!=adapter:
                    raise ValueError("Se evaluaron adaptadores distintos")
                adapter=sha
            values={}
            for case,answer in zip(cases,test,strict=True):
                if answer["id"]!=case["id"] or answer["limit"]!=case["max_tokens"]:
                    raise ValueError("Condiciones distintas")
                values[case["id"]]=score(case,answer,notes,missing)
            references[model]=(report,[x["prompt_tokens"] for x in test])
            scores[model]=values
            combined.setdefault(model,{}).update(values)
        if references["original"]!=references["piloto"]:
            raise ValueError("La pareja de informes usó configuraciones distintas")
        per_suite[label]=summary(cases,scores)
    if args.hoja:
        print(json.dumps(missing,ensure_ascii=False,indent=2,sort_keys=True))
        return
    if missing:
        raise ValueError(f"Faltan {len(missing)} adjudicaciones explícitas. Ejecuta --hoja.")
    total=summary(all_cases,combined)
    passes,retention=decision(total,per_suite,combined,all_cases)
    print(json.dumps(dict(adapter_sha256=adapter,por_banco=per_suite,total=total,regresiones_criticas=retention,
                          merece_confirmacion=passes,por_pregunta=combined),ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
