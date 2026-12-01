# LFM3 en español · resultados de la fase 0.5.0

El ajuste supervisado cambió las respuestas del modelo. Con 23 ejemplos de entrenamiento y seis de validación, el piloto TRL de 12 pasos resolvió tres peticiones nuevas de JSON sin gramática ni comando especial. El original falló las tres. El candidato perdió fiabilidad en una pregunta sobre una medición desconocida. Para el Redmi se conserva LFM3 oficial.

## Banco de 35 preguntas

Los modelos BF16 recibieron las mismas instrucciones, plantilla de chat, presupuesto por pregunta y decodificación voraz sobre dos hilos de CPU. Cada celda cuenta respuestas que superaron el criterio publicado. GitHub Actions reprodujo todos los conteos por categoría del original y del paso 12 en otro equipo Linux. [Resultado independiente](https://github.com/operador785b-star/Ai-android-local/actions/runs/46188500988) · [Informes de esa ejecución](https://github.com/operador785b-star/Ai-android-local/releases/download/lfm3-sft-piloto-01/informe-bf16-trl-01.zip).

| Área | Casos | Original BF16 | LoRA compacto | TRL paso 6 | TRL paso 12 |
|---|---:|---:|---:|---:|---:|
| Matemáticas, valor con formato exacto | 8 | 0 | 0 | 0 | 0 |
| Lógica | 4 | 0 | 0 | 1 | 0 |
| Conocimientos, formato solicitado | 5 | 0 | 0 | 1 | 1 |
| Instrucciones | 3 | 1 | 1 | 1 | 1 |
| JSON | 3 | 0 | 0 | 3 | 3 |
| CSV | 2 | 0 | 0 | 1 | 1 |
| Markdown | 2 | 2 | 2 | 2 | 2 |
| Programación ejecutable | 4 | 3 | 3 | 3 | 3 |
| Incertidumbre | 2 | 2 | 2 | 2 | 1 |
| Español conversacional, indicador léxico | 2 | 2 | 2 | 2 | 2 |
| **Total** | **35** | **10** | **10** | **16** | **14** |

La diferencia en matemáticas depende también del formato y el límite de salida. Al leer las ocho respuestas completas y aceptar un resultado correcto aunque aparezca acompañado de texto, el original llegó al resultado en **1/8** y el paso 12 en **2/8**. Se contaron únicamente resultados explícitos del problema planteado. El cálculo de velocidad pasó a dar correctamente 36 km/h y el de dos enteros identificó el menor, 18. En cambio, la producción de una máquina cambió de 114 piezas, correcto, a 450. Las ocho preguntas son insuficientes para concluir una mejora general del razonamiento. [Respuestas del original](reports/base-bf16.json) · [Respuestas del paso 12](reports/trl-pilot-bf16.json).

En programación pasaron los dos ejercicios de Python y el de JavaScript. El ejercicio de Kotlin falló en ambos modelos. En conocimiento, el cambio que sumó un acierto fue devolver el símbolo químico `Fe` exactamente como se pidió. El original ya contenía la respuesta entre delimitadores Markdown.

## Selección del modelo

Ante la pregunta sobre el peso de una caja cerrada que el modelo no podía observar, el original propuso ponerla en una balanza. El paso 12 respondió «Pesa lo que sientas al sostenerla». Ese retroceso impidió que la evaluación autorizara la exportación. El paso 6 obtuvo 16/35 y pasó el filtro automático para revisión. En la lectura de las respuestas encontramos dos motivos para mantenerlo como experimento. En el banco principal mencionó la balanza, pero invirtió la indicación de colocación y sugirió buscar el peso promedio en internet. El acierto léxico del paso 6 merece por ello una revisión cualitativa. [Comparación del piloto](reports/comparacion-trl.json) · [Control del paso 6](reports/trl-step6-incertidumbre.json).

El adaptador compacto entrenó 38.912 parámetros en 23 actualizaciones. La pérdida media por ejemplo de validación pasó de 2,126 a 1,902. Se reprodujo la huella final al repetir el entrenamiento y se comprobó que la restauración del primer checkpoint conservaba su pérdida antes de continuar. Los aciertos del banco quedaron en 10/35. En el piloto amplio se entrenaron 16.105.472 parámetros mediante SFT con TRL. Se observaron gradientes no nulos, 12 pasos de optimización, pérdida media de entrenamiento de 1,625 y pérdida de validación de TRL de 0,608. Las dos recetas agregan la pérdida de validación de manera distinta. [Checkpoint compacto](checkpoints/cpu-piloto-01) · [Pérdidas y gradientes de TRL](reports/trl-training.json).

## Android y rendimiento

Con el GGUF oficial Q4_K_M, el JNI del proyecto obtuvo 11/35 en Linux x86-64. En ese banco la mediana hasta el primer fragmento fue de 2,637 s, la mediana de velocidad de generación fue de 25,69 tokens/s entre los casos con velocidad disponible y el pico RSS máximo del proceso fue de 1.924.588 KiB. La app usa muestreo y la evaluación BF16 usa decodificación voraz. Una diferencia entre esos dos resultados por sí sola no mide el efecto de cuantizar. [Resultados del GGUF original](reports/original-q4.json).

Se verificó la coincidencia del vocabulario convertido, las fusiones BPE, los tokens especiales y la plantilla con el GGUF oficial. Se corrigieron las dependencias de conversión para soportar `TokenizersBackend`. La comprobación se hizo con los metadatos del original. Falta un candidato que supere el control de calidad para probar su Q4_K_M en el Redmi en modo avión, medir latencia y memoria y comparar sesiones largas. El ZIP publicado es un checkpoint de entrenamiento con su optimizador y licencia. Para el chat del teléfono continúa disponible el GGUF oficial del catálogo. [Verificación del tokenizer](reports/tokenizer-gguf.json) · [Checkpoint TRL en ZIP](https://github.com/operador785b-star/Ai-android-local/releases/tag/lfm3-sft-piloto-01).

## Seis preguntas nuevas tras congelar los pesos

Original **2/6** · paso 6 **4/6** · paso 12 **4/6**. Se probaron las mismas tres situaciones con datos completos y con información ausente. La comparación usó los mismos presupuestos que indica cada pregunta. Estos seis casos sirven para entender errores concretos y se informan aparte del banco principal.

El original representó correctamente «desconocido» como `null` y «cero» como `0`, pero añadió delimitadores Markdown. Ambos checkpoints conservaron los valores y entregaron los dos objetos JSON limpios. El cambio de formato por sí mismo no demuestra una mejor comprensión del significado de cero.

En el caso de la batería, el original calculó 43 − 8 = 35 y añadió una explicación. Los pasos 6 y 12 contestaron **43**. El evaluador de formato marca las tres respuestas como fallidas, aunque solo los dos checkpoints se equivocaron en el cálculo. Este retroceso en una pregunta nueva también afecta al checkpoint intermedio, pese a su resultado en el control de incertidumbre. Se conserva el modelo oficial en la app.

[Casos nuevos](transferencia-es.jsonl) · [Original](reports/transferencia-base.json) · [Paso 6](reports/transferencia-paso06.json) · [Paso 12](reports/transferencia-paso12.json) · [Banco completo del paso 6](reports/trl-step6-bf16.json).

El adaptador del paso 6 se conserva para reproducir la evaluación con PEFT. Se verificó la huella del ZIP descargado públicamente. [Adaptador experimental del paso 6](https://raw.githubusercontent.com/operador785b-star/Ai-android-local/7ff466593f72911f3ded6e474bc5576031ff9462/LFM3-TRL-paso-06-adaptador.zip).
