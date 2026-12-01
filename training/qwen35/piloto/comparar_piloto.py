"""Aplica el verificador congelado a ambos bancos y lista ganancias y regresiones."""
import argparse
import json
import sys
from pathlib import Path

from datos import HERE, NAN, SUITES, audit, rows

sys.path.insert(0,str(NAN/"definitiva"))
from puntuar import metric, read, structured, summary

sys.path.insert(0,str(HERE.parent))
from evaluar import digest, save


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
        if row["category"]=="espanol" and before.get("claridad") and not after.get("claridad"):
            retention.append({"id":row["id"],"metrica":"claridad"})
    passes=all(v["cumple_cobertura"] for v in per_suite.values()) and gains and not retention
    # Dos capacidades primarias predefinidas; se informa el valor exacto junto a este umbral.
    evidence=passes and all(cats[k]["p_signos"]<=0.025 for k in primary)
    return dict(gana_ocho_pp_sin_regresiones_criticas=passes,regresiones_criticas=retention,
                evidencia_en_banco=evidence,alpha_por_capacidad=0.025,
                recomendacion=("confirmacion_independiente" if evidence else
                                "resultado_exploratorio" if passes else "detener_promocion"))


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("resultados",type=Path)
    cli.add_argument("--revision",type=Path)
    mode=cli.add_mutually_exclusive_group()
    mode.add_argument("--hoja",action="store_true")
    mode.add_argument("--guardar",action="store_true",help="Guarda automáticamente la hoja y el informe disponible.")
    args=cli.parse_args()
    audit()
    notes=read(NAN/"definitiva/revision.json") | read(HERE.parent/"revision.json")
    if args.revision:
        notes.update(read(args.revision))
    missing={}
    models=("original","mejor","ultimo")
    combined={name:{} for name in models}
    per_suite={name:{} for name in models[1:]}
    all_cases=[]
    selection=read(args.resultados/"seleccion.json")
    meta_all=None
    cached={}
    for label,path in SUITES.items():
        cases=rows(path)
        all_cases.extend(cases)
        scores={}
        references={}
        for model in models:
            report=read(args.resultados/f"{label}-{model}.json")
            test=report.pop("cases")
            report.pop("peak_rss_kib")
            sha=report.pop("adapter_sha256")
            expected=None if model=="original" else selection["checkpoint"][model]["adapter_sha256"]
            if report.pop("suite")!=digest(path) or selection["bancos"][label]!=digest(path) or sha!=expected:
                raise ValueError("Informe o modelo inesperado")
            experiment=selection["experimento"]
            if any(report[field]!=experiment[key] for field,key in (
                    ("model","model"),("revision","revision"),("weights_sha256","base_sha256"),("dtype","dtype"))):
                raise ValueError("La base o la precisión difiere de la selección")
            if meta_all is None:
                meta_all=report
            if report!=meta_all:
                raise ValueError("Las tres variantes deben usar los mismos parámetros")
            values={}
            for case,answer in zip(cases,test,strict=True):
                if answer["id"]!=case["id"] or answer["limit"]!=case["max_tokens"]:
                    raise ValueError("Condiciones distintas")
                if not 0 < answer["tokens"] <= answer["limit"]:
                    raise ValueError("Recuento de tokens fuera de rango")
                key=(case["id"],answer["answer"],answer["eos"])
                if key not in cached:
                    cached[key]=score(case,answer,notes,missing)
                values[case["id"]]=cached[key]
            references[model]=[x["prompt_tokens"] for x in test]
            scores[model]=values
            combined[model].update(values)
        for candidate in models[1:]:
            if references["original"]!=references[candidate]:
                raise ValueError("Los prompts tuvieron longitudes diferentes")
            per_suite[candidate][label]=summary(cases,{"original":scores["original"],"piloto":scores[candidate]})
    if args.hoja:
        print(json.dumps(missing,ensure_ascii=False,indent=2,sort_keys=True))
        return
    if args.guardar:
        save(args.resultados/"hoja-para-revisar.json",missing)
        if missing:
            save(args.resultados/"comparacion-parcial.json",dict(
                estado="revision_pendiente",pendientes=len(missing),seleccion=selection,
                configuracion=meta_all,por_pregunta=combined))
            print(f"Evaluación guardada. {len(missing)} respuestas requieren revisión humana.",flush=True)
            return
    if missing:
        raise ValueError(f"Faltan {len(missing)} adjudicaciones explícitas. Ejecuta --hoja.")
    comparisons={}
    for candidate in models[1:]:
        comparison={"original":combined["original"],"piloto":combined[candidate]}
        total=summary(all_cases,comparison)
        conclusions=decision(total,per_suite[candidate],comparison,all_cases)
        comparisons[candidate]=dict(por_banco=per_suite[candidate],total=total,**conclusions)
    report=dict(seleccion=selection,configuracion=meta_all,comparaciones=comparisons,
                decision_sobre_mejor_por_validacion=comparisons["mejor"]["recomendacion"],
                por_pregunta=combined)
    if args.guardar:
        save(args.resultados/"comparacion.json",report)
        print(f"Comparación guardada en {args.resultados/'comparacion.json'}",flush=True)
    else:
        print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
