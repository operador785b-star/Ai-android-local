"""Recalcula resultados anteriores al entrenamiento sin regenerar las respuestas."""
import csv
import json
import sys
from pathlib import Path

D3=Path(__file__).resolve().parent
sys.path.insert(0,str(D3.parent/"fase2"))
from comparar import D, HERE, LEGACY, MODELS, SUITES, csv_con_comillas_validas, read, rows
from medir import equivalent, function, json_metrics


def report(model, suite):
    if model in MODELS and suite in LEGACY and MODELS.index(model)<3:
        return read(HERE/"reports"/(LEGACY[suite][MODELS.index(model)]+".json"))
    root=D if model in MODELS and suite!="reserva" else D3
    return read(root/"resultados"/model/(suite+".json"))


def main():
    reviewed=list(csv.DictReader((D/"resultados/revision-numerica.csv").open()))
    old={(r["banco"],r["id"]):r for r in reviewed}
    result={}
    for model in MODELS:
        result[model]={}
        for suite, path in SUITES.items():
            entries={}
            for c,r in zip(rows(path),report(model,suite)["results"],strict=True):
                assert c["id"]==r["id"]
                ans=r["answer"]
                metrics={"criterio_historico":r["passed"]}
                if (suite,c["id"]) in old:
                    review=old[suite,c["id"]]
                    metrics["resultado_numerico_revisado"]=equivalent(review[model],review["esperado"],"hora" if c["id"]=="reloj" else "1")
                if c["check"]=="json":
                    metrics.update(json_metrics(ans,c["expect"]))
                if c["check"]=="function":
                    metrics["ejecuta"]=function(ans,c["expect"])
                if c["check"]=="csv":
                    metrics["csv_estricto"]=r["passed"] and csv_con_comillas_validas(ans)
                entries[c["id"]]=metrics
            result[model][suite]=entries
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
