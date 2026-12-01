# Evaluación independiente de Nanbeige 4.2 3B

**La evaluación no aporta evidencia suficiente para otro ajuste con la receta del piloto.** GitHub Actions ejecutó exactamente los mismos 64 enunciados con el original BF16 y el adaptador LoRA archivado. La ejecución usó solo inferencia, con decodificación voraz, contextos sin historial y máximos de 320 tokens para la mayoría de casos y 384 para código. El resultado describe ese perfil en CPU Linux. [Protocolo](PROTOCOLO.md) · [Flujo ejecutado](https://github.com/operador785b-star/Ai-android-local/actions/runs/46320857932).

## Resultados

| Área | Original | Piloto | Cambio |
|---|---:|---:|---:|
| Matemáticas | 1/20 | 1/20 | 0 pp |
| Programación ejecutable | 13/18 | 13/18 | 0 pp |
| Razonamiento lógico | 6/8 | 6/8 | 0 pp |
| Conocimientos | 4/6 | 4/6 | 0 pp |
| Contenido de tablas | 2/2 | 2/2 | 0 pp |
| Contenido JSON | 1/2 | 1/2 | 0 pp |
| Instrucciones exactas | 1/4 | 1/4 | 0 pp |
| Contenido y utilidad en español | 3/4 | 3/4 | 0 pp |
| ↳ Python | 5/6 | 5/6 | 0 pp |
| ↳ Javascript | 4/6 | 4/6 | 0 pp |
| ↳ Kotlin | 4/6 | 4/6 | 0 pp |

**Cobertura de 64/64 pares, 100 %.** El original llegó a EOS en 61/64 y el piloto en 62/64. Las salidas restantes tenían una conclusión o función verificable antes del corte. Hubo 41 pares con texto idéntico y ningún cambio de acierto por pregunta en las métricas principales. La prueba de signos pareada obtuvo p = 1 en ambas áreas prioritarias. El resultado no demuestra equivalencia general, pero el piloto queda lejos de los ocho puntos de mejora exigidos.

En código, **2/18** respetaron el formato de solo código en cada modelo. En JSON, cada uno produjo **1/2** salidas con sintaxis directa y **1/2** con contenido correcto. Esas fueron salidas distintas. En español, los cuatro textos de cada modelo fueron comprensibles y respetaron las dos frases. Tres cumplieron el criterio de contenido.

## Qué explica los fallos

- **Matemáticas.** Ambos modelos calcularon 13,5 cm en lugar de 27 cm en el desplazamiento del brazo óptico y 15 % en lugar de 50 % en el incremento relativo de la batería. La batería muestra una confusión entre puntos porcentuales y aumento relativo. Ambos errores tienen respuesta completa y formato breve.
- **Código.** Los dos generaron funciones correctas acompañadas de prosa aun cuando el contrato pedía solo código. Otros fallos son de ejecución o cálculo. En Kotlin usaron a + b − 5 donde el precio unitario exigía a × b − 5. En JavaScript cambiaron nblote a nblite y trataron un entero como una lista. En la cuadrícula, la versión que corrigió explícitamente la fórmula se ejecutó separada de los ejemplos y del fragmento sustituido.
- **Español, instrucciones y estructuras.** Ambos dieron consejos utilizables en las preguntas sobre lectura, abrigo y comprobación de pago. En el espejo plano confundieron tamaño aparente con tamaño de la imagen. En JSON preservaron los tipos del pedido dentro de Markdown y en el otro caso trataron «remoto falso» como una clave. En las tablas se distinguió la capitalización de cabeceras del contenido de las celdas.
- **Ambigüedad de la evaluación.** En el caso del vaso se aceptaron las dos explicaciones que distinguen «no roto» de «intacto». Las dos reciben el mismo tratamiento y acumulan un fallo de formato. Con la clave literal congelada, ambos pierden ese acierto y la recomendación es la misma. El caso de JavaScript con descuento admite una lectura proporcional si se omiten las unidades. El contrato y sus vectores representan un importe fijo. Los dos modelos eligieron la lectura proporcional, así que esta decisión tampoco cambia el contraste.

## Reproducción y límite de la conclusión

El banco se registró antes de inferir. No hubo coincidencias de enunciado normalizado con los 126 ejemplos de entrenamiento y los 26 de validación. La similitud textual más alta fue de 0,60 con una petición de tabla que comparte dos valores numéricos y utiliza otros encabezados y otros conceptos. Quitar esa tabla no cambia ninguna métrica prioritaria. Las familias de habilidades comparten operaciones comunes, como descuentos, unidades y contratos de tipos. Esta comprobación se refiere al corpus conocido del proyecto.

Los oráculos matemáticos se verifican mediante aritmética racional, recuento explícito o cálculo de medianas. Dieciocho funciones correctas y dieciocho variantes deliberadamente erróneas verificaron el evaluador ejecutable en CPython, Node y Kotlin. Para probar funciones nuevas, el verificador admite un subconjunto aritmético acotado. Los registros completos incluyen la respuesta emitida, EOS, tokens y los parámetros de cada parte. Las observaciones de español y las respuestas ambiguas se revisaron con una hoja sin nombres de modelo. Hubo un solo revisor.

~~~bash
python training/nanbeige/definitiva/test_banco.py
python training/nanbeige/definitiva/test_puntuar.py
python training/nanbeige/definitiva/puntuar.py training/nanbeige/definitiva/resultados
~~~

[Preguntas y oráculos](casos.jsonl) · [Revisión por respuesta](revision.json) · [Informes y respuestas completas](resultados).
