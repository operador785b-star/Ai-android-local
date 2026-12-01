"""Genera un corpus original en español con validación separada por familia."""
import argparse
import csv
import io
import json
import re
import unicodedata
from collections import Counter
from fractions import Fraction
from pathlib import Path

from programas import PROGRAMS_WITH_LISTS

D = Path(__file__).resolve().parent
ROOT = D.parents[2]


def mathematics(split):
    if split == "train":
        for n in range(6):
            stock, boxes, each, back = 137 + n * 9, 5 + n, 11 + n, 3 + n
            yield "inventario", f"Un taller tiene {stock} pernos. Envía {boxes} cajas de {each} y recibe {back} devueltos. Da el saldo.", stock - boxes * each + back, "pernos", f"{stock} − {boxes} × {each} + {back}"
            base, percent = 160 + n * 40, 5 + n * 5
            yield "recargo", f"Una suscripción de {base} pesos recibe un recargo del {percent} %. Da el precio final.", base * Fraction(100 + percent, 100), "pesos", f"{base} × (1 + {percent}/100)"
            area, wide = 60 + 10 * n, 2 + n
            yield "superficie", f"Dos paneles cubren {area} cm² cada uno. Se descarta un rectángulo de 3 cm por {wide} cm en uno. ¿Qué superficie útil queda?", 2 * area - 3 * wide, "cm²", f"2 × {area} − 3 × {wide}"
            grams, ratio = 360 + 120 * n, n + 1
            yield "porcion", f"Una cocina separa {ratio}/12 de una bolsa de {grams} g para una ración. ¿Cuántos gramos contiene?", grams * Fraction(ratio, 12), "g", f"{grams} × {ratio}/12"
            speed, mins = 4 + n, 3 + n
            yield "distancia", f"Una cinta avanza a {speed} cm/s durante {mins} minutos. ¿Cuántos metros recorre una caja?", speed * mins * Fraction(60, 100), "m", f"{speed} × ({mins} × 60) / 100"
            low, high, group = 12 + n, 21 + n, 2 + n
            yield "media-ponderada", f"Un laboratorio lee {low} grados en {group} sensores y {high} en otros {group*2}. ¿Cuál es el promedio?", Fraction(low * group + high * group * 2, group * 3), "grados", f"({low} × {group} + {high} × {group*2}) / {group*3}"
            plants, pack = 43 + n, 7 + n % 4
            yield "lotes-completos", f"Una cooperativa tiene {plants} plántulas y prepara paquetes de {pack}. ¿Cuántos completos puede enviar?", plants // pack, "paquetes", f"{plants} = {plants//pack} × {pack} + {plants%pack}"
            start, goal = 26 + n, 112 + 5 * n
            yield "visitas", f"Una tarjeta tiene {start} créditos y añade 3 por visita. ¿Cuántas visitas como mínimo permiten alcanzar {goal}?", (goal-start+2)//3, "visitas", f"techo de ({goal} − {start}) / 3"
    else:
        for n in range(3):
            hours, copies = 3+n, 18+6*n
            yield "ritmo-inverso", f"Tres escáneres iguales digitalizan {copies} carpetas en {hours} horas. ¿Cuánto tardan dos al mismo ritmo?", Fraction(3*hours,2), "h", f"{hours} × 3 / 2"
            base = 220+20*n
            yield "dos-descuentos", f"Dos comercios parten de {base} pesos. Uno descuenta 15 % y otro 20 pesos. ¿Cuánto se ahorra eligiendo el más barato?", Fraction(15*base,100)-20, "pesos", f"0,15 × {base} − 20"
            edge=12+3*n
            yield "perimetro", f"Un triángulo isósceles tiene base de {edge} cm y cada lado largo mide el doble. Da el perímetro en mm.", 50*edge, "mm", f"({edge} + 2 × {edge} + 2 × {edge}) × 10"
            part=1+n
            yield "archivo-fracciones", f"Un archivador usa {part}/7 de su capacidad con cartas y 2/7 con dibujos. Son espacios distintos. ¿Qué fracción ocupan juntos?", Fraction(part+2,7), None, f"{part}/7 + 2/7"


PROGRAMS = {
    "train": [
        ("python","subtotal","a * {k} + b",lambda a,b,k:a*k+b,"a elementos cuestan {k} créditos cada uno y b es la tarifa extra. Corrige (a + b) * {k}."),
        ("python","puntos","{k} * a - b",lambda a,b,k:k*a-b,"Cada acierto a vale {k} puntos y hay que descontar b puntos. Corrige la suma de b."),
        ("python","ajuste","b - a + {k}",lambda a,b,k:b-a+k,"a es la lectura inicial y b la final. Calcula el cambio, con signo, más una corrección fija de {k}."),
        ("python","turno","(a + {k}) % b",lambda a,b,k:(a+k)%b,"Avanza {k} turnos desde a en un ciclo de b posiciones, enumeradas desde cero. Supón b > 0."),
        ("javascript","margenCota","a - b + {k}",lambda a,b,k:a-b+k,"a es la cota nueva y b la de referencia. Devuelve cuánto supera la nueva a la referencia y añade {k} por calibración."),
        ("javascript","saldoPuntos","b * {k} - a",lambda a,b,k:b*k-a,"a son puntos gastados y b son cupones de {k} puntos. Devuelve el saldo con signo. Corrige a - b * {k}."),
        ("javascript","cintaTotal","a + {k} * b",lambda a,b,k:a+k*b,"a son centímetros ya medidos y b son tramos de {k} cm. Devuelve el total."),
        ("javascript","repeticiones","(a * {k}) % b",lambda a,b,k:(a*k)%b,"Hay a tiras de {k} cuentas. Se agrupan por b. Devuelve el sobrante. Supón a no negativo y b > 0."),
        ("kotlin","gruposCubiertos","a * b + {k}",lambda a,b,k:a*b+k,"Hay a estantes con b cajas cada uno y {k} cajas fuera. Corrige a * (b + {k})."),
        ("kotlin","distanciaFirmada","b - a - {k}",lambda a,b,k:b-a-k,"a es la posición anterior y b la nueva. Calcula el desplazamiento con signo y resta {k}."),
        ("kotlin","almacenGrupo","(a - {k}) % b",lambda a,b,k:(a-k)%b,"Reserva {k} de a fichas y agrupa las restantes de b en b. Devuelve las sueltas. Supón a >= {k} y b > 0."),
        ("kotlin","unidadesEntrega","{k} * (a + b)",lambda a,b,k:k*(a+b),"Cada bandeja contiene {k} unidades. a y b son lotes de bandejas. Corrige a + b * {k}."),
    ],
    "validation": [
        ("python","repartoEstimado","(a + b - 1) // b + {k}",lambda a,b,k:(a+b-1)//b+k,"Reserva {k} cajas extra tras empaquetar a objetos en el menor número de cajas de capacidad b. a >= 0 y b > 0."),
        ("javascript","horasCobradas","(a + b) * {k}",lambda a,b,k:(a+b)*k,"Dos servicios tardan a y b horas. Cada hora se cobra a {k} unidades. Devuelve el importe."),
        ("kotlin","diferenciaEnvases","{k} * b - {k} * a",lambda a,b,k:k*b-k*a,"Un envase contiene {k} ml. Pasamos de a a b envases. Devuelve el incremento de volumen con signo."),
    ],
}


def programming(split):
    for language, family, expression, expected, description in PROGRAMS[split]:
        for k in ((3,5,8) if split=="train" else (4,7)):
            name = f"{family}{k}"
            expr = expression.format(k=k)
            if language == "python":
                signature = f"def {name}(a, b)"
                answer = f"{signature}:\n    return {expr}"
            elif language == "javascript":
                signature = f"function {name}(a, b)"
                answer = f"{signature} {{ return {expr}; }}"
            else:
                signature = f"fun {name}(a: Int, b: Int): Int"
                answer = f"{signature} = {expr}"
            vectors=[(k,2),(k+6,3),(k+2,7),(k+1,1)]
            if "%" not in expr and "//" not in expr:
                vectors.extend([(0,0),(-4,7),(9,3)])
            spec={"language":language,"name":name,"args":["a","b"],
                  "tests":[[[a,b],expected(a,b,k)] for a,b in vectors]}
            yield family, f"En {language}, entrega solo el código de {signature}. {description.format(k=k)}", answer, spec


FACTS = {
    "train": [
        ("luna","¿Por qué vemos distintas fases de la Luna?","Desde la Tierra vemos distintas porciones de su mitad iluminada conforme la Luna nos orbita.","NASA, Science of the Moon"),
        ("magnetismo","¿Qué polos tienen los dos fragmentos al cortar un imán?","Cada fragmento conserva un polo norte y uno sur.","OpenStax, University Physics, Magnetic Fields and Lines"),
        ("vapor","¿Por qué se empaña un espejo frío en el baño?","El vapor de agua se condensa junto al espejo frío y forma gotas pequeñas.","OpenStax, Chemistry, Phase Transitions"),
        ("papel","¿Qué explica que el agua suba por papel absorbente?","La adhesión a las fibras y la tensión superficial ayudan a que el agua avance por los poros.","OpenStax, College Physics, Cohesion and Adhesion"),
        ("ozono","¿Qué radiación reduce la capa de ozono?","Absorbe gran parte del ultravioleta B. El ultravioleta C queda bloqueado en la atmósfera.","NASA, Ozone Watch"),
        ("carbono","¿De qué gas procede el carbono fijado en la fotosíntesis?","Del dióxido de carbono.","OpenStax, Biology 2e, Overview of Photosynthesis"),
        ("diccionario","¿Qué devuelve dict.get si una clave no existe y no se indicó un valor alternativo?","Devuelve None.","Python Documentation, Mapping Types"),
        ("constante-js","¿Usar const vuelve inmutable un objeto JavaScript?","No. Impide reasignar la variable. Sus propiedades pueden cambiar si el objeto lo permite.","MDN, const"),
        ("clase-kt","¿Qué clase de copia genera copy en una data class de Kotlin?","Una copia superficial. El método usa las propiedades del constructor principal.","Kotlin Documentation, Data classes"),
        ("masa","¿En qué unidades del SI se expresan la masa y el peso?","La masa se expresa en kilogramos. El peso es una fuerza y se expresa en newtons.","BIPM, The International System of Units"),
        ("imprenta","¿Por qué ayudó la imprenta de tipos móviles a producir muchos libros?","Permitía reutilizar los tipos y obtener muchas copias de una composición.","Library of Congress, Gutenberg Bible"),
        ("delta","¿Cómo se forma un delta fluvial?","Se acumulan sedimentos cuando el río pierde capacidad de transporte al desembocar en una masa de agua.","USGS, River Deltas"),
    ],
    "validation": [
        ("hielo","A presión normal, ¿a qué temperatura se funde aproximadamente el hielo puro?","A 0 °C aproximadamente.","OpenStax, Chemistry, Phase Transitions"),
        ("siglas-jvm","¿Qué significan las siglas JVM?","Java Virtual Machine. En español, máquina virtual de Java.","Oracle, Java Virtual Machine Specification"),
    ],
}


def rows():
    result = []
    def add(split, domain, family, question, answer, oracle):
        result.append(dict(id=f"{split}-{len(result)+1:03}",split=split,category=domain,
                           family=family,prompt=question,answer=answer,oracle=oracle))
    for split in ("train","validation"):
        for family, question, value, unit, equation in mathematics(split):
            amount = str(value) + (f" {unit}" if unit else "")
            add(split,"matematicas",family,question,amount+". Cálculo: "+equation+".",dict(quantity=str(value),unit=unit))
        for family, question, answer, spec in programming(split):
            add(split,"programacion",family,question,answer,dict(function=spec))
        if split=="train":
            for lang, name, question, answer, vectors in PROGRAMS_WITH_LISTS:
                add(split,"programacion","listas-"+name,question,answer,dict(program=dict(language=lang,name=name,tests=[[args,value] for args,value in vectors])))
        for family, question, answer, reference in FACTS[split]:
            add(split,"conocimiento",family,question,answer,dict(reference=reference))
        if split=="train":
            for n in range(1,5):
                a,b=3*n+1,2*n+1
                add(split,"logica","cajones",f"Hay {a} cajones y {a*b+1} sobres. ¿Algún cajón debe tener más de {b} sobres? Justifica.",
                    f"Sí. Con un máximo de {b} por cajón cabrían {a*b}. Hay {a*b+1}.",dict(literal="Sí",bound=a*b))
                add(split,"logica","implicacion",f"Si una puerta está abierta {n+1} minutos, se enciende una señal. La señal está encendida. ¿Demuestra que la puerta se abrió ese tiempo?",
                    "No. Puede haber otra causa que encienda la señal.",dict(literal="No"))
                add(split,"logica","tarifa-desconocida",f"Se consumieron {n+2} kWh en un aula. ¿Qué dato falta para calcular el coste de la energía consumida?",
                    "El precio por kWh. El consumo por sí solo no da el coste.",dict(missing="precio por kWh"))
        else:
            for a in (3,6,9):
                add(split,"logica","interseccion",f"En un grupo de {a+9} personas, {a+5} leen un boletín y 7 leen otro. ¿Cuál es el mínimo que lee ambos?",
                    "3. La suma de ambos grupos supera en 3 el tamaño total.",dict(quantity="3"))
        for n in (2,4,6):
            if split=="train":
                obj={"confirmados":n,"observaciones":[],"abierto":False}
                add(split,"estructura","json-informe",f"Solo JSON con confirmados igual al entero {n}, observaciones como lista vacía y abierto falso.",
                    json.dumps(obj,ensure_ascii=False),{"json":obj})
                values=[["sede","nota"],[str(n),'Señal "lista"']]
                stream=io.StringIO()
                csv.writer(stream,lineterminator="\n").writerows(values)
                add(split,"estructura","csv-cita",f"Solo CSV. Encabezados sede,nota. Sede {n} tiene como nota literal Señal \"lista\".",
                    stream.getvalue().rstrip(),{"csv":values})
                table=[["actividad","semanas"],["leer",str(n)],["practicar",str(n+3)]]
                add(split,"estructura","markdown-agenda",f"Solo tabla Markdown con encabezados actividad y semanas. Usa leer {n} y practicar {n+3}, en ese orden.",
                    f"| actividad | semanas |\n|---|---:|\n| leer | {n} |\n| practicar | {n+3} |",{"markdown":table})
                answer=f"{n+8}|{n+1}|{n}"
                add(split,"instrucciones","orden-numerico",f"Ordena de mayor a menor {n+1}, {n}, {n+8}. Devuelve solo los números separados por |.",answer,dict(literal=answer))
            else:
                obj={"medidas":[{"largo":n,"ancho":None}]}
                add(split,"estructura","json-inventario",f"Solo JSON con medidas como lista de un objeto. Dentro, largo es {n} y ancho es desconocido y debe ser null.",
                    json.dumps(obj,ensure_ascii=False),{"json":obj})
    return result


def normalize(text):
    return re.sub(r"\W+"," ",unicodedata.normalize("NFKC",text).casefold()).strip()


def check_split(data):
    banks = sorted((ROOT/"evaluation").glob("*.jsonl"))
    banks += [ROOT/"training/lfm3"/name for name in ("holdout.jsonl","transferencia-es.jsonl","fase2/nuevas.jsonl",
               "fase3/reserva.jsonl","fase3/sonda.jsonl")]
    banks += [D.parent/"reserva.jsonl",D.parent/"control.jsonl",D/"casos.jsonl"]
    held = [json.loads(line) for path in banks if path.exists() for line in path.read_text().splitlines() if line.strip()]
    held_prompts={normalize(row["prompt"]) for row in held if "prompt" in row}
    seen=set()
    families={}
    for row in data:
        key=normalize(row["prompt"])
        if key in seen or key in held_prompts or families.setdefault(row["family"],row["split"])!=row["split"]:
            raise ValueError(f"Solapamiento de corpus: {row['id']}")
        seen.add(key)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output",type=Path)
    cli.add_argument("--check",action="store_true")
    args=cli.parse_args()
    data=rows()
    check_split(data)
    content="".join(json.dumps(row,ensure_ascii=False,separators=(",",":"))+"\n" for row in data)
    if args.check:
        if args.output.read_text()!=content:
            raise ValueError("El JSONL no coincide con la fuente")
    else:
        args.output.write_text(content)
    print(Counter((r["split"],r["category"]) for r in data))


if __name__ == "__main__":
    main()
