# LFM3 · resultados de la segunda fase

Entrenamos y restauramos dos adaptadores del paso 6. A recuperó la entrega de un objeto JSON sin delimitadores y siguió resolviendo tres operaciones del banco histórico. En matemáticas nuevas pasó de dos resultados numéricos correctos a uno. B alcanzó 17/35 en el histórico, pero empeoró en velocidad, razonamiento sobre una medición y cumplimiento de una petición de código. Ambos quedan como experimentos. El modelo de uso en el Redmi sigue siendo el LFM3 oficial. [Entrenamiento y evaluaciones en GitHub Actions](https://github.com/operador785b-star/Ai-android-local/actions/runs/46234382900).

## Resultados comparables

Cada columna corresponde a una regla distinta. Los tres bancos tienen 62 preguntas en total. Las ocho matemáticas nuevas son un subconjunto del banco de 21. El JSON cuenta objetos directamente analizables con los tipos y valores pedidos. Programación cuenta las funciones con el nombre solicitado que pasan los vectores tras extraer el código. Los aciertos generales usan el evaluador congelado.

| Estado BF16 | Histórico /35 | Transferencia /6 | Nuevas /21 | Matemáticas históricas con resultado /8 | Matemáticas nuevas con resultado /8 | JSON directo /7 | Código ejecutable /7 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original | 10 | 2 | 1 | 1 | 2 | 0 | 5 |
| Paso 6 | 16 | 4 | 6 | 3 | 2 | 6 | 5 |
| Paso 12 | 14 | 4 | 7 | 2 | 2 | 7 | 5 |
| A | 16 | 5 | 7 | 3 | 1 | 7 | 5 |
| B | 17 | 4 | 6 | 2 | 2 | 7 | 5 |

El original entregó los valores correctos en los siete JSON dentro de bloques Markdown. Todos los demás también acertaron los valores al permitir esos delimitadores. En código, el evaluador inicial exigía además ajustarse a su forma de función. Sobre los tres ejercicios nuevos concedió 0 al original, 2 al paso 6, 2 al paso 12, 2 a A y 1 a B. Una segunda prueba ejecutó los fragmentos completos de Python, Kotlin y JavaScript sobre los vectores fijados. Verificó las funciones Python y Kotlin nuevas en los cinco modelos. La resta de JavaScript quedó invertida en todos. B repitió la definición de Python dos veces y el original añadió prosa. La revisión ejecutable permite ver esos dos incumplimientos por separado de la aritmética. [Pruebas de código](resultados/ejecutables.json) · [Respuestas y comparación pareada](resultados/comparacion.json).

## Qué ganó y perdió cada candidato

**A frente al paso 6.** Ambos pasaron las mismas 16 preguntas históricas. A pasó de 4/6 a 5/6 en transferencia al escribir 36 donde el paso 6 escribía 36.0. Produjo el nuevo JSON de la puerta directamente y así pasó de 6/21 a 7/21. Perdió la solución de la fracción libre. El paso 6 calculaba 5/12, mientras que A restó a partir de 1/3 y agotó la salida tras cuestionar su propio resultado. El paso 12 y B también obtuvieron 5/12. A repitió el 43 inicial en la prueba de batería, donde el original sí había calculado 35.

**B frente al paso 6.** Los dos aciertos históricos añadidos fueron Japón y Urano sin punto final. El paso 6 ya identificaba ambos. Se perdió la respuesta aceptada sobre cómo pesar una caja, y la nueva instrucción de pesarla abierta y restar ese peso es incorrecta. En el histórico pasó de calcular 36 km/h a dar 1,5. En transferencia escribió 51 al descontar 8 puntos de una batería al 43 % y 24 para un trayecto de 72 km en 2 horas. El paso 6 acertaba el segundo cálculo. En las preguntas nuevas B también obtuvo 6/21, con un JSON adicional correcto y una entrega de Python duplicada. [Detalle semántico de las 18 preguntas numéricas](resultados/revision-numerica.csv).

**Frente al original y al paso 12.** Los dos candidatos conservaron la ventaja de los primeros adaptadores al entregar JSON directo. A retuvo los problemas históricos de cuadernos, velocidad y los dos enteros, frente a dos de ellos para el paso 12. B retuvo cuadernos y enteros. El original acertó el problema de producción con 114 piezas y los dos candidatos lo fallaron. En las preguntas nuevas el original resolvió escala y mediana. B, el paso 6 y el paso 12 resolvieron fracciones y peaje. A solo resolvió peaje. Los cinco tuvieron dificultades en las unidades, la mezcla, los votos y el reloj. [Análisis de los tres estados de referencia](REFERENCIAS.md).

**Dos límites del banco.** El analizador CSV aceptó comillas literales dentro de un campo sin entrecomillar. Al comprobar también su escapado, ninguna variante resolvió el CSV nuevo. La expresión regular del pluviómetro acepta «marca» incluso cuando el modelo pide la marca comercial y falta la lectura actual. El informe conserva el veredicto original para mantener la comparación y documenta ambos falsos positivos. Las respuestas truncadas se conservan tal como se generaron. El valor numérico solo recibe crédito si aparece como resultado explícito del problema.

## Entrenamiento y trazabilidad

Se usaron 23 ejemplos de repetición y 28 nuevos, con seis ejemplos adicionales para validación. Cada candidato partió de los mismos pesos del paso 6. El modelo base permaneció congelado. Los dos usaron rango LoRA 16, alpha 32, dropout 0,05, AdamW, recorte de gradiente a 1,0, semilla 42 y un recorrido por los mismos 51 ejemplos. El cálculo se ejecutó en CPU Linux x86-64 con base BF16. Las tres variables que cambiaron entre A y B fueron las proyecciones actualizadas, la tasa y el número de actualizaciones. Este ensayo no permite atribuir causalidad a una sola.

| Ensayo | Tensores LoRA actualizados | Parámetros entrenables | Acumulación | Tasa | Pasos | Pérdida de validación antes → después |
|---|---:|---:|---:|---:|---:|---|
| A, últimas 6 capas | 72 | 4.030.464 | 4 | 0,00003 | 13 | 0,6990 → 0,6879 |
| B, proyección w2 de las 24 capas | 48 | 3.735.552 | 2 | 0,00006 | 26 | 0,6990 → 0,6444 |

Los registros contienen pérdidas por ejemplo, normas de gradiente finitas y positivas, nombres de tensores, huellas y orden de los ejemplos. Cada checkpoint completo se volvió a cargar para generar sus respuestas. La comparación binaria de cada adaptador reconstruido desde su ZIP contra los pesos evaluados pasó. El paso 6 conserva su huella anterior. [Registro A](resultados/A/training.json) · [Registro B](resultados/B/training.json) · [Restauración y reproducción](README.md).

El primer trabajo de A agotó el límite de 90 minutos. El reintento completó entrenamiento y evaluación. Para la comparación se usaron los tres informes históricos y los tres de transferencia publicados en la fase anterior, las tres reevaluaciones de referencia sobre preguntas nuevas y los seis informes nuevos de los candidatos. Una réplica local adicional del original obtuvo 2/21 frente a 1/21 en Actions. El único cambio de veredicto fue la mediana: ambas ejecuciones dieron 161 y solo la local lo entregó sin explicación. Las diferencias de redacción entre CPU con BF16 limitan el significado de cambios de un punto. [Réplica local completa](resultados/original/replica-local-nuevas.json).

Las 14 pruebas automatizadas del corpus y los evaluadores pasaron (5 del corpus previo, 3 del evaluador previo y 6 de esta fase). Las respuestas y los registros permiten repetir los análisis. Hubo una sola semilla de entrenamiento, un conjunto público pequeño y una revisión semántica sin segundo evaluador independiente. La pérdida bajó en los seis ejemplos de validación, pero las generaciones nuevas revelaron regresiones aritméticas. El criterio fijado para exportar a GGUF sigue pendiente. El rendimiento y la calidad de estos dos adaptadores cuantizados en el Redmi quedan sin medir.
