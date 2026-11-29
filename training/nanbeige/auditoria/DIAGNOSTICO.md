# Diagnóstico técnico de Nanbeige 4.2 3B

La comparación anterior mezcló tres clases de fallo. Los límites de 75 tokens en matemáticas y 90 en código cortaron respuestas en progreso. Las conversiones equivocadas, el error en «un cuarto» y las respuestas de lógica ya se podían identificar antes del corte. JSON dentro de Markdown y mayúsculas incorrectas en cabeceras fueron incumplimientos de formato con datos correctos. El desglose cubre las 18 preguntas y reutiliza las respuestas originales y el control de 192 tokens. [Auditoría por pregunta](auditoria-previa.tsv) · [Respuestas anteriores](../resultados).

## Plantilla y generación

Compilé y ejecuté ChatPrompt.kt y EngineProfile.kt tal como están en el repositorio, con dos tipos mínimos de apoyo en una prueba de consola. En un turno nuevo y en otro con historial, el texto coincide byte por byte con el que renderiza el tokenizer oficial con el mismo mensaje de sistema, enable_thinking=false y preserve_thinking=false. La prueba también confirma que el tokenizer puede insertar un BOS adicional si se activa add_special_tokens. El banco HF desactiva esa inserción porque la plantilla ya contiene marcadores de turno. El JNI solicita tokens especiales al vocabulario GGUF. Esta prueba compara el texto y demuestra el comportamiento del tokenizer HF. La paridad de IDs entre ambos motores queda fuera de este ensayo. [Prueba y datos](verificar_plantilla.py) · [Resultado](resultados/plantilla.json).

| Condición | Perfil de auditoría BF16 | Perfil Nanbeige en Android | Valores publicados por Nanbeige |
|---|---|---|---|
| Plantilla | Mensaje de sistema corto en español y bloque think vacío | Mensaje de sistema propio y bloque think vacío | Chat template configurable |
| Muestreo | Voraz, do_sample=false | Temperatura 0,7, top-k 20 y top-p 0,95 | Temperatura 0,6, top-k 20 y top-p 0,95 |
| Parada | EOS 166101 o máximo de salida | Token EOG o máximo, con control de cancelación y demora | EOS 166101 en generation_config.json |
| Bloque think | Prefijado vacío, sin veto de logits | Puede vetar sus marcadores si el vocabulario los expone como un token | enable_thinking configurable |
| Salida | Antes 75/90 y control a 192. Auditoría a 384 | 512 por defecto, opciones de 256, 512 y 1.024 según contexto | Según caso de uso y hardware |
| Contexto | Un turno, tokens de entrada contados aparte | 2.048 por defecto. Nanbeige puede asignar menos, según entrada y salida reservada | 262.144 de máximo publicado |

La configuración oficial de muestreo no estaba activa en los experimentos. Se escogió decodificación voraz para comparar los mismos pesos en condiciones deterministas. Los ensayos compartieron el perfil y EOS. La repetición exacta de respuestas en los dos pesos da evidencia sobre ese perfil, con generalización incierta a muestreo, modo de razonamiento y GGUF. [Configuración oficial](https://huggingface.co/Nanbeige/Nanbeige4.2-3B/blob/b82e54bd609793562a75cbf9337970a93369eab5/generation_config.json) · [Perfil Android](../../../app/src/main/cpp/native_engine.cpp).

## Causas plausibles del piloto

- **Presupuesto y evaluación.** Los seis cálculos de cada variante en ambos presupuestos anteriores agotaron la salida. La falta de un resultado bajo el límite es una observación válida sobre la respuesta utilizable. Los pasos parciales correctos no reciben el mismo veredicto que errores visibles, como un factor de conversión incorrecto.
- **Contratos de programación.** Python pasó el caso anterior con la corrección de frontera y la firma pedida. Eso valida una función elemental. En JavaScript la instrucción «devuelve una sola función» deja dudas sobre el tipo de retorno. En Kotlin el valor matemático del módulo era correcto cuando apareció, pero sobrantes y sueltos incumplen el contrato de invocar sobrante. Los cuerpos también incumplían la forma de expresión pedida. Calificar por contrato, pruebas funcionales y estilo evita atribuir toda la pérdida al algoritmo.
- **Dosis de ajuste.** El adaptador archivado contiene 92.160 valores FP32 de rango 4 repartidos en dos proyecciones de la última capa física. El modelo reutiliza la capa en las dos pasadas. Hubo seis actualizaciones y gradientes válidos. El descenso de 2,9351 a 2,9214 en seis ejemplos de validación representa 0,47 %. Los 23 pares supervisados y esas seis muestras dejan poca evidencia de transferencia. Los resultados no aíslan el efecto individual de tasa, rango, capa, mezcla o número de pasos. [Registro del piloto](../resultados/training.json).

## Reevaluación pareada

La única ejecución nueva hizo inferencia en CPU con los pesos BF16 oficiales y ese mismo adaptador, en cuatro hilos, sin actualizar parámetros. En ambos se aplicó la misma plantilla, decodificación voraz, EOS y límite de 384 tokens. El banco pide el resultado matemático primero y una explicación breve. También explicita qué se cuenta en las insignias, qué tipo retorna JavaScript y qué firma exige Kotlin. Se añadió una corrección Python sobre unidades. Al cambiar redacción y presupuesto conjuntamente, una diferencia frente al banco anterior no permite aislar el efecto del límite. La comparación entre los dos pesos sí mantiene todas esas condiciones iguales. [Ejecución](https://github.com/operador785b-star/Ai-android-local/actions/runs/46312466393) · [Preguntas](casos.jsonl).

| Indicador | Original | Piloto |
|---|---:|---:|
| Respuestas con EOS | 9/9 | 9/9 |
| Matemáticas con un resultado final correcto | 2/6 | 2/6 |
| Resultado matemático correcto en la primera línea | 0/6 | 0/6 |
| Código que pasa los vectores tras extraerlo | 3/3 | 3/3 |
| Entrega de solo código, aceptando una cerca Markdown | 1/3 | 1/3 |

El original corrigió al final la conversión decimal y llegó a 900 MB. El piloto mantuvo el factor de 1.024 y respondió 921,6 MB. En insignias el original omitió las nueve pendientes y obtuvo 70. El piloto rectificó ese valor y obtuvo 79. Ambos corrigieron al final la fracción libre a 11/24. Los demás fallaron. Por ejemplo, ambos escribieron 18 km/h mientras mostraban una operación que daba 9 km/h, y ambos sumaron 120 y 35 para responder 155 ml en vez de recuperar 765 ml. Estos errores aparecen en respuestas terminadas. [Revisión de salidas](revision.json) · [Original completo](resultados/original.json) · [Piloto completo](resultados/piloto.json).

Las dos versiones pasan los cuatro vectores del problema Python de unidades y agregan explicación. Con el contrato explícito, JavaScript retorna un número con fin menos inicio y pasa los cuatro vectores, incluidos ascenso, descenso y cero. Kotlin conserva finalmente la firma sobrante y pasa los cuatro vectores. La prueba compila el bloque real después de reconocer únicamente la sintaxis revisada de las dos validaciones y el cálculo del módulo. La respuesta incluye prosa y un bloque con return pese a que se pidió solo la función en forma de expresión. [Puntuación reproducible](resultados/comparacion.json) · [Comprobador](puntuar.py).

**Decisión.** Posponer el segundo ajuste. El corte anterior ocultaba aciertos y errores. La prueba actual ya logró respuestas completas y mostró errores conceptuales compartidos, con una ganancia y una pérdida del piloto y sin diferencia en el total de ninguna de las dos áreas principales. Nueve casos diagnósticos permiten localizar problemas. La decisión sobre una nueva receta requiere el banco por familias y la ampliación del corpus establecidos abajo.

## Corpus para un futuro ajuste

Preparé 126 pares de entrenamiento y 26 de validación. En entrenamiento hay 48 de matemáticas, 42 de programación repartidos por igual entre Python, JavaScript y Kotlin, 12 de lógica, 12 de conocimientos, nueve de datos estructurados y tres de instrucciones. Los casos de código cubren entradas límite, orden de operandos, signos, casos vacíos, depuración y contratos de nombres. Las matemáticas incluyen cantidades, porcentajes, fracciones, conversiones, promedios, empaquetado y ecuaciones. Hay ejemplos de resultado primero y una comprobación corta, además de código sin prosa cuando se solicita.

El generador separa familias entre entrenamiento y validación y coteja enunciados normalizados con las reservas de Nanbeige, LFM3 y los bancos de la aplicación. Los oráculos fijan cantidades, tipos, contenido y vectores. La comprobación ejecutó las 48 soluciones de código de referencia, incluidas las de validación, y contrastó 60 resultados matemáticos con respuestas calculadas por separado. Las referencias de las 14 fichas de conocimiento quedan registradas para revisión editorial. Los textos y programas nuevos se ofrecen bajo CC0 1.0. Un grupo de variantes numéricas de la misma plantilla cuenta como una familia a efectos de muestreo y análisis. El tokenizer oficial aceptó las 152 secuencias con la máscara de respuesta del repositorio. La secuencia más larga tuvo 189 tokens. El corpus es una semilla verificable. La ampliación debe añadir problemas y familias, con revisión de hechos y paráfrasis, antes de multiplicar variantes. [Corpus](corpus-propuesto.jsonl) · [Generador](corpus_propuesto.py) · [Verificador](test_corpus_propuesto.py) · [CC0](https://creativecommons.org/publicdomain/zero/1.0/legalcode.es).

## Recursos y criterio para decidir

El checkpoint base tiene 4,17 mil millones de valores incluidos embeddings y salida. En BF16 ocupan unos 7,77 GiB en disco. El piloto en Linux alcanzó 8,00 GiB RSS en la referencia y 8,43 GiB en el proceso del ajuste, que también incluyó la evaluación. Las mediciones son de CPU y el contexto de entrenamiento más largo del piloto fue de 120 tokens. Para un futuro ajuste se estima el siguiente margen con lote 1, acumulación, activaciones BF16, caché de inferencia desactivada y checkpointing de gradiente. La capa compartida evita duplicar pesos y sigue ejecutándose dos veces.

| Técnica | Memoria esperada durante SFT | Punto de partida |
|---|---:|---|
| LoRA sobre base BF16 | 12–16 GiB de VRAM estimados a 512 tokens | GPU con BF16 y 16 GiB. 24 GiB si se necesita holgura para secuencias más largas |
| QLoRA NF4 con doble cuantización | 8–12 GiB estimados a 512 tokens | 12–16 GiB y prueba de carga, gradientes, restauración y fusión. Compatibilidad de Nanbeige con bitsandbytes pendiente |

En QLoRA el tronco lineal cuantizado rondaría 1,5 GiB de códigos antes de escalas. Embeddings y salida pueden sumar aproximadamente 1,9 GiB en BF16 o 3,8 GiB si ambos pasan a FP32. Activaciones, desquantización temporal, buffers y asignador explican la diferencia entre esos pisos teóricos y la VRAM estimada. La RAM y la temperatura del Redmi se evalúan con el GGUF y son otro presupuesto. Reserva al menos 20 GB en el entorno de entrenamiento. Para una posterior conversión completa que mantenga fuente, fusión y GGUF a la vez, usa 32 GB o más. [Documentación de cuantización NF4 de Transformers](https://huggingface.co/docs/transformers/quantization/bitsandbytes) · [QLoRA](https://arxiv.org/abs/2305.14314).

**Antes de autorizar un segundo entrenamiento:** fija un banco nuevo por familias, con al menos 40 problemas de matemáticas, 15 funciones por lenguaje y 20 controles de hechos, español e instrucciones. Asegura oráculos independientes y al menos dos datos de frontera por función. Comprueba que al menos el 95 % de las respuestas sean puntuables bajo un presupuesto declarado de antemano y que haya fallos conceptuales repetidos en dos familias de matemáticas y dos de programación. Revisa que el corpus aporte al menos tres familias correctivas distintas por tipo de error y separa explícitamente las familias de las reservas. Verifica la memoria del perfil elegido mediante carga y una pasada de evaluación con la longitud máxima prevista. El descenso de la pérdida del piloto no basta para autorizar otro ajuste.

**Antes de promover un segundo checkpoint:** conserva el primer piloto y el original como referencias, congela una sola receta y exige al menos 8 puntos porcentuales de ganancia en matemáticas y programación sobre una reserva cerrada. Registra pares ganados y perdidos y un intervalo pareado del 95 % por familia. Solo una ganancia con señal positiva en ambas áreas, sin pérdidas de contrato importantes ni caída de más de cinco puntos en los controles, justificaría una exportación posterior. Si el banco es demasiado pequeño para sostener esa conclusión, el resultado sigue siendo exploratorio. Una respuesta correcta en la prueba de GPU no sustituye las pruebas de Q4_K_M y del teléfono.

Como estimación de tiempo, un futuro conjunto de 600 ejemplos con 256 tokens medios supondría unos 154.000 tokens procesados por época. Con una tasa efectiva hipotética de 25 a 100 tokens de entrenamiento por segundo, una época llevaría aproximadamente 102 a 26 minutos más validación. Son escenarios de planificación. Hay que medir la tasa, la memoria pico y la estabilidad con la receta real antes de reservar una ejecución larga. El piloto actual no aporta una medición de entrenamiento en GPU.

## Reproducción sin actualizar pesos

El verificador de corpus utiliza CPython, Node.js y Kotlin CLI con JDK. La comprobación de plantilla usa los metadatos del commit oficial que fija modelo.py. Para reproducir el banco completo usa el flujo de GitHub o el entorno CPU fijado en el directorio padre.

~~~bash
python training/nanbeige/auditoria/corpus_propuesto.py training/nanbeige/auditoria/corpus-propuesto.jsonl --check
python training/nanbeige/auditoria/test_corpus_propuesto.py
python training/nanbeige/auditoria/verificar_plantilla.py
unzip -q training/nanbeige/resultados/adaptador-piloto.zip -d /tmp/nanbeige-auditoria
python training/nanbeige/auditoria/inferir.py /tmp/nanbeige-auditoria/adapter /tmp/nanbeige-auditoria/respuestas
~~~

[Flujo de inferencia](../../../.github/workflows/nanbeige-auditoria.yml) · [Entorno de ejecución](../README.md).
