"""Evalúa las respuestas nuevas y reutiliza los veredictos archivados de Nanbeige."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
from statistics import median

D=Path(__file__).resolve().parent
ROOT=D.parents[1]
NAN=D.parent/"nanbeige/definitiva"
sys.path.insert(0,str(NAN))
from puntuar import metric, read, summary

MATCH=("suite","system","backend","torch","dtype","threads","device","sampling","use_cache",
       "enable_thinking","preserve_thinking")


def performance(parts):
    cases=[c for part in parts for c in part["cases"]]
    times=[c["seconds"] for c in cases]
    return dict(mediana_segundos=median(times),mediana_tokens=median(c["tokens"] for c in cases),
                mediana_tokens_por_s=median(c["tokens"]/c["seconds"] for c in cases),
                suma_segundos=sum(times),rss_pico_kib=max(p["peak_rss_kib"] for p in parts),
                rss_mediana_picos_kib=median(p["peak_rss_kib"] for p in parts),
                cpu=sorted({p["cpu"] for p in parts if "cpu" in p}))


def q4_archive():
    files=[read(ROOT/"evaluation/results"/(m+".json")) for m in ("qwen35","nanbeige")]
    if files[0]["suite_sha256"]!=files[1]["suite_sha256"]:
        raise ValueError("Bancos JNI históricos distintos")
    for k in ("threads","context","seed","json_object","system_sha256"):
        if files[0].get(k)!=files[1].get(k):
            raise ValueError("Configuraciones JNI históricas distintas")
    data={}
    for q in files:
        parts=[r["metrics"] for r in q["results"]]
        data[q["profile"]]=dict(mediana_primer_fragmento_ms=median(x["primer_fragmento_ms"] for x in parts),
            mediana_tokens_por_s=median(x["tokens_por_segundo"] for x in parts if x["tokens_por_segundo"] is not None),
            pico_rss_kib=max(x["pico_rss_proceso_kib"] for x in parts),n=len(parts),
            threads=q["threads"],context=q["context"],suite=q["suite_sha256"])
    return data


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("resultados",type=Path)
    cli.add_argument("--hoja",action="store_true")
    args=cli.parse_args()
    source=NAN/"casos.jsonl"
    cases=[json.loads(line) for line in source.read_text().splitlines()]
    official=read(NAN/"resultados/comparacion.json")
    digest=hashlib.sha256(source.read_bytes()).hexdigest()
    archive=[read(NAN/"resultados"/str(i)/"original.json") for i in range(8)]
    notes=read(NAN/"revision.json") | (read(D/"revision.json") if (D/"revision.json").exists() else {})
    rows,missing={},{}
    files=[read(args.resultados/str(i)/"qwen.json") for i in range(4)]
    for i,f in enumerate(files):
        if f["suite"]!=digest or any(f[k]!=official["config"][k] for k in MATCH):
            raise ValueError("Perfil no comparable con el original archivado")
        if (f["parte"],f["partes"],f["weights_sha256"],f["revision"]) != (
            i,4,"aa33250c4fc64891ddfaba3a314fd9542ea371843c387178b425fbcc5ed680b1",
            "15852e8c16360a2fea060d615a32b45270f8a8fc"):
            raise ValueError(f"Identidad inesperada en parte {i}")
        for c,a in zip(cases[i::4],f["cases"],strict=True):
            if a["id"]!=c["id"] or a["limit"]!=c["max_tokens"] or not 0<a["tokens"]<=a["limit"]:
                raise ValueError(f"Entrada distinta: {c['id']}")
            rows[c["id"]]=metric(c,a,notes,missing,True)
    if args.hoja:
        print(json.dumps(missing,ensure_ascii=False,indent=2,sort_keys=True))
        return
    if missing:
        raise ValueError(f"Faltan {len(missing)} revisiones")
    before=official["por_pregunta"]["original"]
    stats=summary(cases,dict(original=before,piloto=rows))
    for values in stats["categorias"].values():
        values["nanbeige"]=values.pop("original")
        values["qwen"]=values.pop("piloto")
        values["secundarios"]["nanbeige"]=values["secundarios"].pop("original")
        values["secundarios"]["qwen"]=values["secundarios"].pop("piloto")
    langs={}
    for language in ("python","javascript","kotlin"):
        ids=[c["id"] for c in cases if c["check"]=="function" and c["expect"]["language"]==language]
        langs[language]={m:sum(records[i]["correcto"] for i in ids) for m,records in (("nanbeige",before),("qwen",rows))}
    meta={k:v for k,v in files[0].items() if k not in ("cases","peak_rss_kib","parte","cpu")}
    hosts={host:performance([f for f in files if f["cpu"]==host]) | {
        "casos":sum(len(f["cases"]) for f in files if f["cpu"]==host)}
        for host in sorted({f["cpu"] for f in files})}
    print(json.dumps(dict(**stats,programacion_por_lenguaje=langs,qwen_config=meta,nanbeige_config=official["config"],
        linux_bf16=dict(nanbeige=performance(archive),qwen=performance(files),qwen_por_cpu=hosts),linux_jni_q4_archivado=q4_archive(),
        qwen_por_pregunta=rows),ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
