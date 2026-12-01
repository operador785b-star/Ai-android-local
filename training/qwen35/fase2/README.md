# Recuperación de capacidades de Qwen3.5-2B

El piloto FP16 de 38 pasos terminó en Tesla T4. El paso 38 fue el mejor por pérdida de validación. En las 89 preguntas comparables, pasó de 39 a 37 aciertos. El adaptador ganó cinco preguntas, perdió siete y emitió un final de secuencia en las 89. La segunda fase queda preparada para evaluarse y entrenarse posteriormente. [Auditoría por pregunta](auditoria.json).

## Qué cambió en el piloto

| Capacidad | Original | Paso 38 | Saldo |
| --- | ---: | ---: | ---: |
| Matemáticas | 4/28 | 2/28 | −7,14 pp |
| Programación ejecutable | 15/24 | 15/24 | 0 pp |
| Instrucciones exactas | 3/5 | 0/5 | −60 pp |
| Contenido JSON | 2/3 | 1/3 | −33,33 pp |
| Lógica | 6/11 | 8/11 | +18,18 pp |
| Conocimiento general | 7/8 | 8/8 | +12,50 pp |
| Tablas | 1/3 | 2/3 | +33,33 pp |
| Español y CSV | 1/7 | 1/7 | 0 pp |

| Preguntas que perdieron un acierto | Observación |
| --- | --- |
| `m-obra` y `m-caja` | El original devolvió 4 días y 144 pesos. El adaptador devolvió 3 días y 216 pesos. Esos resultados son incorrectos con o sin puntuación. |
| `i-orden`, `i-etiqueta` y `qw-test-instrucciones-lit` | Añadió un punto, cambió un salto de línea por un espacio o añadió un espacio después de la coma. Eran salidas literales. |
| `j-stock` | La cadena `"005"` pasó a `005` sin comillas. El resultado perdió el tipo solicitado y su sintaxis JSON dejó de ser válida. |
| `qw-test-reservaLote` | La expresión agrupada `(a + b) * 5` pasó a `a + b * 5`. Las pruebas ejecutables detectaron el cambio. |

El saldo de código oculta dos cambios. El adaptador recuperó un módulo en JavaScript y perdió la agrupación de Kotlin. En las seis preguntas de código del banco nuevo pasó de **2/6 a 1/6**. Conservó la entrega exclusiva de código en las 24. De los dos aciertos nuevos en lógica, uno depende de aceptar la interpretación de `l-vaso`. Si se excluye esa pregunta, el saldo de lógica es de un acierto. En la salida preliminar de Colab hubo once falsos negativos de compilación o ejecución Kotlin, seis del original y cinco del adaptador. La comparación final ejecutó esas respuestas con Kotlin 2.0.20 y corrigió la puntuación. Los siete retrocesos anteriores permanecieron después de esa corrección.

### Causas probables

- **La validación medía la reproducción de respuestas de referencia.** Su pérdida descendió de 1,5370 a 0,8195 en diez mediciones consecutivas. La pérdida media de los primeros cuatro lotes fue 1,6481 y la de los cuatro últimos 0,6713. Los lotes tenían ejemplos distintos, por lo que esta última diferencia es descriptiva. La curva no muestra el patrón clásico de sobreajuste con pérdida de validación ascendente. Los resultados son compatibles con adaptación a un corpus estrecho que no preservó algunas conductas de salida.
- **La validación dejó fuera capacidades protegidas.** Había 15 ejemplos matemáticos, nueve de código, cuatro de lógica, cuatro de estructura y tres de conocimiento. Tenía cero casos de instrucciones exactas y de español de conversación. Los 56 ejemplos de matemáticas y 48 de código de entrenamiento aportaron el **75,1 % de los tokens supervisados**. En matemáticas, 48 de los 56 eran variantes de ocho plantillas aritméticas. Las instrucciones exactas aportaron 25 tokens en cuatro ejemplos y había cuatro ejemplos de JSON. El desequilibrio y la repetición de plantillas son causas plausibles, aunque el piloto no los aísla experimentalmente.
- **Cambió la tendencia a cerrar con puntuación.** En 32 respuestas históricas de matemáticas, lógica e instrucciones, el original terminó con punto en cero y el adaptador en 31. Esa tendencia explica tres pérdidas de formato. Las dos cantidades incorrectas y el error aritmético de Kotlin requieren atención aparte.
- **La ejecución numérica fue estable dentro de lo registrado.** La escala FP16 se mantuvo en 128. La norma del gradiente antes del recorte osciló entre 0,9945 y 3,5575, con 37 de 38 pasos por encima del umbral de 1. El recorte actuó con frecuencia. Eso motiva probar una actualización más conservadora, pero la tasa de aprendizaje, el recorte y la mezcla no pueden identificarse como causas individuales con un solo piloto.

### Qué checkpoints merecen evaluación

Se conservaron los pasos **004, 008, 012, 016, 020, 024, 028, 032, 036 y 038**. Por prioridad, compararía el original con **008** y **024** en la validación separada de esta fase. Cubren una adaptación temprana y otra intermedia, con pérdidas de 1,4364 y 1,0217 en la validación anterior. El paso 038 ya tiene 89 respuestas calificadas y su resultado sigue siendo el referente para las regresiones. Solo conocemos la pérdida de los pasos anteriores en el corpus original. Aún no medimos si conservan más capacidades. Evaluarlos reutiliza adaptadores existentes y cuesta inferencia, sin repetir el entrenamiento.

## Corpus propuesto

| Capacidad | Entrenamiento | Validación | Reserva |
| --- | ---: | ---: | ---: |
| Matemáticas | 20 | 8 | 8 |
| Código ejecutable | 18 | 6 | 6 |
| Razonamiento | 8 | 3 | 3 |
| Conocimiento | 6 | 3 | 2 |
| Español | 6 | 2 | 2 |
| Instrucciones exactas | 6 | 3 | 2 |
| JSON | 4 | 3 | 2 |
| Markdown | 2 | 1 | 1 |
| CSV | 2 | 1 | 1 |
| **Total** | **72** | **30** | **27** |

Se trasladan 49 ejemplos del entrenamiento anterior con su respuesta original. Incluyen seis funciones por lenguaje, una por familia de Python, JavaScript y Kotlin. Los 23 ejemplos nuevos de entrenamiento cubren fracciones, unidades, cero, signos, porcentaje compuesto, restricciones literales y explicaciones breves. Los 30 casos de validación protegen el formato y las capacidades que faltaron en el primer piloto. Los 27 de reserva tienen enunciados y referencias verificables. El cargador entrega al entrenamiento solo los 72 ejemplos y al cálculo de pérdida solo los 30 de validación.

Los datos fijan sus huellas. Sus verificadores comparan enunciados normalizados y plantillas con números reemplazados contra el corpus anterior y las reservas conocidas del proyecto. Comprueban familias e identificadores. El control de duplicados es textual. Los esquemas de salida y las habilidades generales se repiten entre particiones con enunciados y soluciones diferentes. El banco de 89 se mantiene como control de regresiones porque ya se examinó al diseñar esta fase. La reserva de 27 se usa una vez después de decidir qué adaptador se evalúa.

Los oráculos nuevos recalculan 24 cantidades con fracciones exactas, ejecutan 12 funciones con vectores y verifican los literales, los tipos de JSON, las tablas y CSV. Los casos de español tienen rúbricas editoriales. Se verificó la plantilla con el tokenizer oficial, con máximos de **120/192 tokens** en entrenamiento y **135/192** en validación. Las fuentes factuales incluyen el sistema de anillos de Saturno, la evaporación, el martillo del oído medio, la clorofila y la candela. Los textos nuevos y referencias de la fase se ofrecen bajo CC0. [NASA](https://science.nasa.gov/saturn/facts/) · [IUPAC](https://goldbook.iupac.org/terms/view/E02227) · [NIDCD](https://www.nidcd.nih.gov/health/how-do-we-hear) · [OpenStax](https://openstax.org/books/biology-2e/pages/8-2-the-light-dependent-reactions-of-photosynthesis) · [BIPM](https://www.bipm.org/en/si-base-units/candela) · [CC0](https://creativecommons.org/publicdomain/zero/1.0/legalcode.es).

## Receta propuesta y criterio de salida

La opción `--recuperacion` prepara un único ensayo desde los pesos oficiales. Conserva FP16 en T4, LoRA de rango 8 y alfa 16, las 12 capas y el lote de una secuencia con acumulación de cuatro. Reduce la tasa de aprendizaje de **5×10⁻⁵ a 2×10⁻⁵**, limita el recorrido a **18 pasos** y mide pérdida en los pasos 6, 12 y 18. La parada por pérdida usa paciencia de dos validaciones con mejora mínima de 0,002. Mantener rango y capas reduce diferencias con el primer piloto. La mezcla, la tasa y el presupuesto cambian juntos, por lo que una mejora futura se atribuiría a la receta completa. Reducir rango a 4 sería una hipótesis posterior con la mezcla y el presupuesto fijos.

1. En validación, exige cobertura pareada ≥95 %, una ganancia de al menos una pregunta matemática y que se conserven los aciertos protegidos del original, incluida la entrega exclusiva de código, el formato literal y los tipos JSON. Si ningún paso pasa, se detiene la promoción. El selector prioriza aciertos matemáticos, después código y después el total. Con empate elige un nombre de paso anterior, usando etiquetas con ceros iniciales. La pérdida del entrenamiento queda como diagnóstico.
2. Solo el checkpoint elegido por validación pasa a la reserva nueva. Requiere al menos **+8 puntos porcentuales** en matemáticas y código, sin retrocesos protegidos. Contrasta el candidato con los 89 casos ya conocidos para detectar regresiones. El original y el candidato deben tener plantilla, límites, precisión y decodificación idénticos en cada comparación.
3. Un resultado favorable en la reserva es exploratorio. En seis programas, una sola pregunta vale 16,7 puntos porcentuales y aun seis victorias sin pérdidas darían `p = 0,03125` en una prueba bilateral de signos. Para promover un modelo se necesita confirmación pareada con más casos inéditos, especialmente de código, y la misma regla de protección. Si esa prueba resulta insuficiente, se conserva el original y se detiene la exportación.

### Recursos

El primer piloto midió 185,6 s en total, con 68,8 s en actualizaciones y 33,2 s en las validaciones periódicas. El pico fue 4,64 GiB asignados y 6,62 GiB reservados. Los pesos oficiales ocupan 4,55 GB. La receta conserva el mismo modelo, rango, capas y límite de contexto. Una T4 de 16 GB, espacio local para dependencias y pesos y unos **10 GB libres** son los requisitos de partida. Como estimación, el piloto reducido puede tomar **2–4 minutos** con la T4, según la carga y descarga. La evaluación de dos adaptadores existentes en 30 casos ronda **70 segundos de generación** según la velocidad observada, más carga y compilación. La disponibilidad de Colab y las adjudicaciones pueden alargar el tiempo; las cifras nuevas son estimaciones.

## Reproducibilidad

El primer piloto y sus checkpoints se conservan. Los comandos siguientes separan la auditoría de la evaluación y del entrenamiento. La evaluación y el entrenamiento son posibilidades preparadas para una fase autorizada posterior.

~~~bash
# Auditoría de archivos existentes y pruebas de los datos nuevos
python training/qwen35/fase2/auditar_piloto.py /ruta/a/los/informes-del-piloto
python training/qwen35/fase2/verificar_datos.py --tokenizer /ruta/al/tokenizer-oficial

# Comparación de checkpoints existentes en CUDA. Los adaptadores se leen de Drive.
python training/qwen35/fase2/evaluar_recuperacion.py inferir validation /ruta/validacion-v1 \
  --checkpoint paso-008=/ruta/piloto-01/entrenamiento/paso-008 \
  --checkpoint paso-024=/ruta/piloto-01/entrenamiento/paso-024 \
  --checkpoint paso-038=/ruta/piloto-01/entrenamiento/paso-038
python training/qwen35/fase2/evaluar_recuperacion.py puntuar validation /ruta/validacion-v1 \
  --checkpoint paso-008=/ruta/piloto-01/entrenamiento/paso-008 \
  --checkpoint paso-024=/ruta/piloto-01/entrenamiento/paso-024 \
  --checkpoint paso-038=/ruta/piloto-01/entrenamiento/paso-038

# Segundo ensayo, solo en una fase posterior, con una carpeta de trabajo distinta.
python training/qwen35/piloto/entrenar.py /ruta/piloto-02/entrenamiento \
  --precision fp16 --perfil-t4-verificado --recuperacion
~~~

El calificador ejecuta una función de referencia por lenguaje antes de puntuar. Si falla, detiene la evaluación para evitar que un problema del ejecutor se cuente como un fallo del modelo. Deja una hoja ciega `hoja.json` si requiere adjudicación, que recibe luego como `--revision`. El informe conserva el perfil de inferencia y las puntuaciones de las cuatro variantes por pregunta. Para el segundo piloto, la validación de sus propios pasos se guarda en otra carpeta. El evaluador de la reserva exige `--seleccion` y verifica que el adaptador coincida con el elegido por validación.

### Estado de la comparación

Se comprobaron la identidad y la integridad de los adaptadores privados de los pasos 008, 024 y 038. El control en Linux ejecutó los cuatro modelos en **9 de los 30 casos de validación**, con CPU, dos hilos y pesos oficiales convertidos de BF16 a FP16 en una copia temporal. Las 36 respuestas alcanzaron un final de secuencia. Se usaron el mismo tokenizer, la plantilla oficial sin pensamiento, decodificación voraz y los límites originales de 320 o 384 tokens. El entorno carecía de CUDA y la validación completa quedó pendiente. Este control no participa en la selección ni se combina con el banco anterior de 89 casos. [Respuestas y puntuaciones](control-parcial-linux.json).

| Capacidad probada | Original | Paso 008 | Paso 024 | Paso 038 |
| --- | ---: | ---: | ---: | ---: |
| Matemáticas | 0/3 | 0/3 | 0/3 | 0/3 |
| Kotlin ejecutable | 0/1 | 1/1 | 1/1 | 0/1 |
| Lógica con salida literal | 1/1 | 1/1 | 1/1 | 0/1 |
| Español, contenido | 0/1 | 0/1 | 0/1 | 0/1 |
| Conocimiento general | 1/1 | 1/1 | 1/1 | 1/1 |
| JSON, contenido | 0/1 | 0/1 | 0/1 | 0/1 |
| Instrucción exacta | 1/1 | 1/1 | 1/1 | 1/1 |
| **Total parcial** | **3/9** | **4/9** | **4/9** | **2/9** |

En `qr-planos-aumento`, los pasos 008 y 024 pasaron cuatro vectores con Kotlin 2.0.20. El original generó Scala y el paso 038 falló por la expresión del área. En `qr-luz-con-horario`, el paso 038 acertó el sentido de la respuesta y perdió el punto por añadir puntuación a la salida literal. En `qr-caja-registro` las cuatro salidas eran JSON sintácticamente válido, con claves diferentes de las esperadas. Las cuatro respuestas en español eran legibles y atribuyeron incorrectamente la reducción de fricción a caminar más despacio.

Los pasos 008 y 024 merecen completar la comparación por la mejora puntual en Kotlin. La muestra actual no demuestra una ganancia matemática ni conservación suficiente de las demás capacidades. La selección sigue pendiente y la reserva continúa sin ejecutarse. Conviene resolver la selección antes de decidir si se usa la receta FP16 de 18 pasos ya preparada.

El cuaderno de selección ejecuta únicamente inferencias con los checkpoints existentes. Guarda respuestas, revisión y selección en la carpeta privada `Qwen35-piloto-01-FP16/seleccion-checkpoints-t4`. Si hay una hoja de revisión pendiente, la reserva espera el archivo `validacion/revision.json`. Si la validación termina sin candidato elegible, la reserva permanece cerrada. Las ejecuciones completas se reutilizan al volver a calificar.

### Segunda generación

La entrada de terminal para una T4 ya asignada es `python training/qwen35/fase2/evaluar_colab.py /ruta/Qwen35-piloto-01-FP16 --entorno /ruta/local --segunda-generacion`. El directorio del piloto debe contener los checkpoints privados en `entrenamiento/`. El proceso utiliza el entorno FP16 existente y escribe en `seleccion-segunda-generacion/`.

Para el primer piloto se conservan 36 respuestas Linux con huella fija y se generan las 84 pendientes en CUDA. Cada pregunta se compara en el mismo dispositivo entre las cuatro variantes. El informe identifica los nueve casos de CPU. Esta combinación de dispositivos limita la extrapolación de las métricas a un único motor. Las cadenas literales se comparan punto por punto y los fallos incluyen las dos representaciones escapadas y la posición de la primera diferencia.

La selección admite los pasos 008 y 024. El paso 038 se conserva como comparador con regresiones históricas documentadas. Una hoja pendiente de revisión interrumpe el proceso antes de tomar la decisión. Con la opción de segunda generación, una validación completa sin candidato habilita el piloto de recuperación desde Qwen oficial. Usa la receta de 72 ejemplos, 30 de validación, FP16, tasa 0,00002 y hasta 18 pasos. Guarda checkpoints cada seis pasos de actualización o al alcanzar el límite.

El segundo piloto contrasta sus checkpoints con el original y con la referencia anterior que conserva más métricas protegidas, desempatando por matemáticas y programación. Se reutilizan las 21 respuestas CUDA por referencia y se completan sus nueve restantes en CUDA para comparar el segundo piloto íntegramente en ese dispositivo. La reserva queda asociada a la huella del único adaptador elegido. Las 27 preguntas sirven para confirmación exploratoria. Un acierto representa 12,5 puntos porcentuales en sus ocho problemas matemáticos y 16,7 en sus seis programas.
