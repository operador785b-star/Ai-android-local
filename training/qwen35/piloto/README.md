# Primer piloto LoRA de Qwen3.5-2B

La base es Qwen/Qwen3.5-2B, revisión 15852e8c16360a2fea060d615a32b45270f8a8fc y licencia Apache 2.0. El cargador descarga el safetensors oficial y verifica su SHA-256. Se usa Qwen3_5ForConditionalGeneration de Transformers 5.20.2. La arquitectura tiene 18 capas de atención lineal y seis completas. Se ajustan únicamente las proyecciones de salida de atención y MLP en las últimas 12 capas físicas. El script valida 24 módulos nn.Linear y 1.179.648 parámetros LoRA de rango 8. Se congela el modelo base, incluida la rama visual. [Modelo oficial](https://huggingface.co/Qwen/Qwen3.5-2B/tree/15852e8c16360a2fea060d615a32b45270f8a8fc) · [Licencia](https://huggingface.co/Qwen/Qwen3.5-2B/blob/15852e8c16360a2fea060d615a32b45270f8a8fc/LICENSE).

El tokenizer y la plantilla son los del checkpoint. Se usa el perfil de conversación del banco de 64 casos, con el bloque de pensamiento vacío. Se enmascara el prompt y se supervisa la respuesta con su marcador de fin de turno. Se verificaron los 186 ejemplos con el tokenizer oficial. El máximo observado fue 166 tokens en entrenamiento y 120 en validación. Los límites son 192 para FP16 y 256 para BF16. [Comparación BF16 del original](../RESULTADOS.md) · [Registro de la prueba FP16](resultados/preflight-fp16-cpu.json).

## Datos y receta

Se combinan 126 ejemplos previos de entrenamiento y 26 de validación bajo CC0 con 25 y nueve ejemplos nuevos, respectivamente. La ampliación cubre unidades, porcentajes, aritmética de varios pasos, lógica, depuración, hechos educativos, tablas y límites de lo que el asistente puede verificar. Incluye seis funciones nuevas de entrenamiento repartidas por igual entre Python, JavaScript y Kotlin. Hay 25 preguntas nuevas reservadas, incluidas seis funciones ejecutables y ocho operaciones matemáticas. Los 64 casos históricos detectan regresiones. La comprobación coteja enunciados normalizados y separa familias entre entrenamiento y validación. Se recalcularon 19 soluciones numéricas nuevas, se ejecutaron 15 funciones de referencia con vectores y se verificaron CSV, Markdown y JSON. Los nuevos textos, referencias de código y preguntas reservadas se ofrecen bajo CC0. La comprobación de contaminación cubre el corpus conocido del proyecto. [Ampliación](ampliacion.jsonl) · [Reserva](evaluacion.jsonl) · [Pruebas](test_datos.py) · [Corpus de origen](../../nanbeige/auditoria/DIAGNOSTICO.md) · [CC0](https://creativecommons.org/publicdomain/zero/1.0/legalcode.es).

AdamW con tasa 0,00005, semilla 42, rango 8, alfa 16, lote de una secuencia y acumulación de cuatro. El piloto usa hasta 38 actualizaciones y mide la pérdida media por token supervisado cada cuatro pasos y al final. Tres validaciones consecutivas sin una mejora de 0,002 detienen el ajuste. El menor valor de validación identifica el mejor checkpoint, incluso si la diferencia es menor de 0,002. Los checkpoints guardan el adaptador, el optimizador, el escalador FP16, los estados de aleatoriedad, las métricas y las huellas de los archivos. Al reanudar, se verifica la pérdida restaurada. Si hay un checkpoint más reciente dañado, se conserva en una carpeta aparte y se retoma el último íntegro. Para reanudar conserva la versión de PyTorch y el tipo de GPU.

El arranque comprueba las huellas y el tamaño de los cuatro archivos fijados. Coteja identificadores y enunciados normalizados, y comprueba que las familias de entrenamiento y validación estén separadas. Un cotejo adicional de los 89 enunciados con los 186 ejemplos sustituyó números por un marcador y no halló duplicados. Los casos más parecidos de Markdown comparten instrucciones de formato y tienen columnas y datos diferentes. Estos controles cubren los conjuntos conocidos del proyecto.

## Verificaciones y ejecución

El perfil T4 carga los pesos congelados en FP16 y conserva los adaptadores y AdamW en FP32. Usa gradient checkpointing no reentrante, desactiva el caché durante entrenamiento y conserva los cálculos FP32 internos de la atención lineal. `GradScaler` empieza en 128. Una pérdida NaN o Inf detiene la ejecución. Si los gradientes se desbordan, reduce la escala a la mitad y repite ese grupo, con un máximo de tres intentos. La prueba corta verifica que AdamW hizo exactamente una actualización, que cambió al menos un peso LoRA y que la pérdida posterior es finita.

Los umbrales preventivos son 10 GiB de VRAM libre antes de cargar el modelo y 3 GiB libres tras cargar el modelo y los adaptadores. El archivo oficial pesa 4,55 GB. La prueba aplica una sola actualización con los cuatro ejemplos más largos de entrenamiento. Registra VRAM libre y picos de memoria CUDA asignada y reservada, tiempos, gradiente, pérdidas y escala en `prueba-una-actualizacion.json`. Los picos corresponden al asignador de PyTorch. La prueba conserva el informe y descarta el adaptador temporal. El piloto está desactivado por defecto y, en FP16, requiere un informe favorable para el mismo entorno. La evaluación pareada usa la precisión del checkpoint para ambas variantes.

En CPU con PyTorch 2.14.1 se verificó una actualización LoRA con pesos sintéticos y la clase real de Qwen, con atención lineal y completa. Un desbordamiento inducido redujo la escala de 128 a 64 antes de la única actualización. Se comprobó que los pesos congelados quedaron iguales, que se restauraron el adaptador y el escalador, y que la fusión y la generación con caché funcionaron en la prueba sintética. También se repitió la ruta BF16.

### Resultado en una T4 de Colab

La captura compartida por el usuario muestra **PRUEBA SUPERADA** con los pesos oficiales de Qwen3.5-2B en FP16, una Tesla T4 y PyTorch 2.14.1+cu130. El cuaderno registró una actualización, 24 proyecciones LoRA y un lote de una secuencia con acumulación de cuatro.

| Métrica | Valor observado |
| --- | --- |
| Duración de la prueba de actualización | 7,24 s |
| Pérdida en los cuatro ejemplos antes y después | 0,4346 → 0,4219 |
| Norma del gradiente | 0,6561 |
| Escala inicial y final | 128 → 128 |
| Pico de VRAM asignada y reservada por PyTorch | 4,62 y 4,76 GiB |
| VRAM libre al terminar | 9,51 GiB de 14,56 GiB |

La duración incluye medir la pérdida antes y después de actualizar. La descarga y la carga del modelo ocurrieron antes de esa medición. La pérdida se midió sobre los mismos cuatro ejemplos del paso. La calidad del adaptador requiere la evaluación independiente. Durante la instalación, pip mostró un conflicto entre el paquete `datasets` de Colab y la versión de Hugging Face Hub fijada para el piloto. El cargador del piloto lee los corpus JSONL sin usar `datasets`, y la actualización terminó correctamente. [Cuaderno ejecutado](https://colab.research.google.com/github/operador785b-star/Ai-android-local/blob/066be8a31ca82f477b7277584166f709f5bd79c8/training/qwen35/piloto/Colab-Prueba.ipynb).

### Desde Android

Para probar una sola actualización, abre el cuaderno de un paso, selecciona T4 GPU y toca ▶. El resultado aparece al final de la celda y se guarda temporalmente en la sesión. El cuaderno completo conserva el flujo con Drive para entrenar y evaluar más adelante. [Abrir la prueba de un paso](https://colab.research.google.com/github/operador785b-star/Ai-android-local/blob/inferencia-local/training/qwen35/piloto/Colab-Prueba.ipynb).

### Ejecutar el piloto completo

1. Abre el cuaderno en Chrome. Si el menú no aparece, activa **Sitio de escritorio**. Selecciona **GPU T4** en una sesión gratuita disponible y ejecuta **1** y **2**. Pulsa **3A** para usar Drive o **3B. Continuar sin Drive** si falla su autorización. El paso 3B guarda el trabajo en el disco temporal de Colab.
2. Pulsa ▶ en **4. Entrenar o reanudar**. En la Tesla T4 con PyTorch 2.14.1+cu130, se reutiliza la evidencia de la prueba corta. Con Drive, los checkpoints y `final.json` quedan en `Mi unidad/IA-Local/Qwen35-piloto-01-FP16/entrenamiento/`. En el modo temporal se actualiza `Qwen35-respaldo.zip` tras cada checkpoint. Puedes descargarlo desde **Archivos** mientras el piloto corre o con el paso **7** antes de cerrar la sesión.
3. Cuando aparezca **Piloto completado**, pulsa ▶ en **5. Evaluar original, mejor y último**. Guarda las respuestas en `evaluacion/`. Las respuestas completas ya generadas se reutilizan cuando el entorno coincide. Si hay adjudicaciones pendientes, descarga **hoja-para-revisar.json** o compártela para revisarla. Tras guardar **revision.json** en esa carpeta, ejecuta **6. Calcular la comparación**. [Abrir el piloto en Colab](https://colab.research.google.com/github/operador785b-star/Ai-android-local/blob/inferencia-local/training/qwen35/piloto/Colab.ipynb).

Para ejecutar el cuaderno publicado, usa los botones ▶ sin editar las celdas. Si Colab muestra cambios propuestos por Gemini en una copia anterior, pulsa **Cancelar** y abre el enlace del cuaderno publicado. El instalador reutiliza el PyTorch CUDA de Colab y usa el pip de la sesión para instalar paquetes precompilados desde PyPI dentro del entorno virtual, incluso si ese entorno quedó sin pip. Si falla, las últimas líneas visibles muestran la causa. La sesión guarda la salida completa en `/content/ia-local-qwen-pip.log`.

El entorno virtual de LoRA denso oculta el backend opcional TorchAO, que Colab puede traer en una versión incompatible con PEFT. La preparación comprueba que PEFT pueda crear un adaptador sobre una capa lineal pequeña antes de que la prueba cargue Qwen.

Para retomar el modo temporal tras perder la sesión, ejecuta **1**, **2**, **3B** y **3C. Restaurar respaldo**. Selecciona el ZIP que guardaste en el teléfono y pulsa **4**. Si el piloto ya terminó, el paso **5** retoma la evaluación. Descarga un respaldo actualizado con **7** cuando quieras conservar los resultados de evaluación. El respaldo contiene adaptadores, estados de entrenamiento e informes. Los pesos oficiales se obtienen de Hugging Face. Si Colab borra la sesión, solo se puede recuperar el progreso incluido en el ZIP que hayas descargado.

## Comparación y promoción

El cuaderno fija la selección antes de generar respuestas. Evalúa el original, el mejor adaptador por validación y el último con la misma GPU, precisión, decodificación voraz, plantilla y presupuestos. Si los dos nombres apuntan al mismo paso, se reutilizan sus respuestas. La hoja ciega facilita revisar cálculos, código fallido y español. La referencia original en GPU forma parte de la comparación, pues sus kernels pueden producir respuestas diferentes del archivo Linux. El último checkpoint se incluye como diagnóstico de la trayectoria.

El criterio exige 95 % de pares evaluables por banco y al menos ocho puntos porcentuales de mejora en cada capacidad primaria, matemáticas y código. También exige avanzar en la reserva y conservar las capacidades protegidas, incluida la claridad en español y la entrega exclusiva de código. El comparador registra aciertos, retrocesos, formato y respuestas truncadas por pregunta. La prueba exacta de signos usa un umbral de 0,025 por capacidad primaria. Con 28 preguntas matemáticas y 24 de código, cruzar el umbral de ocho puntos porcentuales puede ser un resultado exploratorio. La recomendación se basa en el checkpoint elegido por validación y su evidencia independiente.

La revisión de llama.cpp utilizada por la app reconoce Qwen3_5ForConditionalGeneration. La fusión del adaptador efectivo, la conversión y la cuantización Q4_K_M se condicionan a evidencia de calidad. La ruta posterior debe verificar logits o salidas antes y después de fusionar, cotejar plantilla y tokens especiales, comprobar la huella del GGUF y probar el JNI. La verificación del Redmi incluirá compatibilidad de importación, memoria y tiempo al primer fragmento. [Conversor fijado](https://github.com/ggml-org/llama.cpp/blob/171527522610996f5f0acf12334e185156ca8f44/conversion/qwen.py).

**Estado.** La prueba de una actualización con pesos oficiales pasó en la T4. El piloto completo, la evaluación independiente y el GGUF personalizado siguen pendientes.

## Comandos de verificación

Usa Python 3.12 con las dependencias de requirements.txt, Node.js, Java y Kotlin CLI 2.0.20. El directorio pasado a preflight contiene config.json, tokenizer.json, tokenizer_config.json y chat_template.jinja del modelo oficial fijado. La prueba sintética puede ejecutarse con PyTorch CPU.

~~~bash
python training/qwen35/piloto/test_datos.py -v
python training/qwen35/piloto/preflight.py /ruta/a/metadatos-oficiales --fp16
# Usa el perfil publicado en una Tesla T4 con PyTorch 2.14.1+cu130.
python training/qwen35/piloto/entrenar.py /ruta/al/piloto --precision fp16 --perfil-t4-verificado
python training/qwen35/piloto/evaluar_pareja.py /ruta/al/piloto /ruta/a/evaluacion
python training/qwen35/piloto/comparar_piloto.py /ruta/a/evaluacion --hoja
~~~
