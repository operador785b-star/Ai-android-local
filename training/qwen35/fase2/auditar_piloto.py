"""Reconstruye el diagnóstico a partir de los informes ya guardados, sin inferencia."""
import argparse
import json
import statistics
from collections import Counter
from pathlib import Path

from corpus_recuperacion import HERE
from datos import SUITES, audit, rows


REVIEW = {
    "m-obra": ("resultado", "Pasa de 4 a 3 días; ambas respuestas finalizan con una cantidad."),
    "m-caja": ("resultado", "Pasa de 144 a 216 pesos; el valor de referencia es 144."),
    "p-empaque": ("ejecucion", "Sustituye una división errónea por el resto módulo siete."),
    "l-tripla": ("razonamiento", "Cambia B por C, el elemento correcto."),
    "l-vaso": ("interpretacion", "El verificador acepta SÍ; el enunciado admite matices sobre intacto y no roto."),
    "j-stock": ("formato_y_tipo", "Emite 005 sin comillas; pierde el tipo cadena y produce JSON inválido."),
    "i-orden": ("formato", "Añade un punto final a la secuencia solicitada."),
    "i-etiqueta": ("formato", "Sustituye el salto de línea por un espacio y añade puntos."),
    "qw-test-reservaLote": ("ejecucion", "Multiplica solo b en lugar de multiplicar la suma a + b."),
    "qw-test-columna": ("conocimiento", "Identifica riñón en lugar de páncreas."),
    "qw-test-tablas-flores": ("formato", "Conserva los datos de la tabla e iguala la capitalización pedida."),
    "qw-test-instrucciones-lit": ("formato", "Añade un espacio tras la coma y un punto final."),
}


def mean_loss(records):
    return round(statistics.mean(row["perdida"] for row in records), 6)


def build(directory):
    def read(name):
        return json.loads((directory / name).read_text())

    corpus = audit()
    final, state = read("final.json"), read("metricas.json")
    final_scores = read("comparacion.json")
    partial = read("comparacion-parcial.json")
    metrics = final_scores["por_pregunta"]
    if final["paso_final"] != 38 or state["paso"] != 38 or final["mejor_checkpoint"] != "paso-038":
        raise ValueError("Esta auditoría corresponde al piloto que terminó en el paso 38.")
    results, recovered = [], []
    historical_punctuation = Counter()
    for name, path in SUITES.items():
        original = read(f"{name}-original.json")["cases"]
        adjusted = read(f"{name}-mejor.json")["cases"]
        if read(f"{name}-ultimo.json")["cases"] != adjusted:
            raise ValueError("Mejor y último deben ser el mismo checkpoint.")
        for case, before, after in zip(rows(path), original, adjusted, strict=True):
            key = case["id"]
            if not key == before["id"] == after["id"] or before["prompt_tokens"] != after["prompt_tokens"]:
                raise ValueError(f"Comparación incompatible: {key}")
            pair = {}
            for role, answer in (("original", before), ("mejor", after)):
                grade = metrics[role][key]
                pair[role] = dict(correcto=bool(grade.get("correcto")), formato=grade.get("formato"),
                                  eos=answer["eos"], tokens=answer["tokens"])
                if name == "historico" and case["category"] in {"matematicas","logica","instrucciones"}:
                    historical_punctuation[role] += answer["answer"].strip().endswith(".")
                if (case["check"] == "function" and grade.get("correcto")
                        and not partial["por_pregunta"][role][key].get("correcto")):
                    recovered.append(dict(id=key,modelo=role,lenguaje=case["expect"]["language"]))
            delta = int(pair["mejor"]["correcto"])-int(pair["original"]["correcto"])
            if delta and key not in REVIEW:
                raise ValueError(f"Cambio de acierto sin auditoría: {key}")
            result = dict(id=key,banco=name,capacidad=case["category"],**pair,
                          delta=delta,cambio_de_texto=before["answer"]!=after["answer"])
            if key in REVIEW:
                result.update(tipo=REVIEW[key][0],nota=REVIEW[key][1])
            results.append(result)
    steps = state["train_steps"]
    return dict(
        fuente=dict(paso=state["paso"],precision=state["experiment"]["dtype"],gpu=state["experiment"]["gpu"]),
        corpus={split: dict(Counter(row["category"] for row in group)) for split,group in corpus.items()},
        entrenamiento=dict(pasos=len(steps),perdida_primeros_cuatro=mean_loss(steps[:4]),
                           perdida_ultimos_cuatro=mean_loss(steps[-4:]),escalas=sorted({x["escala"] for x in steps}),
                           gradiente_superior_a_uno=sum(x["gradiente"]>1 for x in steps),
                           validacion_base=state["validacion_original"],validaciones=state["validaciones"],
                           segundos_pasos=round(sum(x["segundos"] for x in steps),3),
                           segundos_validacion=round(sum(x["segundos"] for x in state["validaciones"]),3),
                           segundos_acumulados=round(final["tiempo_acumulado_s"],3),vram=final["vram_pico"]),
        total=len(results),ganadas=sum(x["delta"]==1 for x in results),perdidas=sum(x["delta"]==-1 for x in results),
        aciertos={role:sum(row[role]["correcto"] for row in results) for role in ("original","mejor")},
        punto_final_en_matematicas_logica_instrucciones_historicas=dict(historical_punctuation),
        validaciones_de_codigo_recuperadas=recovered,por_pregunta=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("resultados",type=Path,help="Carpeta con informes y respuestas del primer piloto.")
    args = parser.parse_args()
    print(json.dumps(build(args.resultados),ensure_ascii=False,indent=2))
