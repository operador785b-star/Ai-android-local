# Primer piloto LoRA de Qwen3.5-2B

La base es Qwen/Qwen3.5-2B, revisión 15852e8c16360a2fea060d615a32b45270f8a8fc y licencia Apache 2.0. El cargador descarga el safetensors oficial y verifica su SHA-256. Se usa Qwen3_5ForConditionalGeneration de Transformers 5.20.2. La arquitectura tiene 18 capas de atención lineal y seis completas. Se ajustan únicamente las proyecciones de salida de atención y MLP en las últimas 12 capas físicas. El script valida 24 módulos nn.Linear y 1.179.648 parámetros LoRA de rango 8. Se congela el modelo base, incluida la rama visual. [Modelo oficial](https://huggingface.co/Qwen/Qwen3.5-2B/tree/15852e8c16360a2fea060d615a32b45270f8a8fc) · [Licencia](https://huggingface.co/Qwen/Qwen3.5-2B/blob/15852e8c16360a2fea060d615a32b45270f8a8fc/LICENSE).

El tokenizer y la plantilla son los del checkpoint. Se usa el perfil de conversación del banco de 64 casos, con el bloque de pensamiento vacío. Se enmascara el prompt y se supervisa la respuesta con su marcador de fin de turno. El preflight verificó las fronteras de la máscara de los 186 ejemplos con el tokenizer oficial. El mayor tiene 166 tokens, dentro del máximo de 256. [Comparación BF16 del original](../RESULTADOS.md) · [Registro de la prueba](resultados/preflight-cpu.json).

## Datos y receta

Se combinan 126 ejemplos previos de entrenamiento y 26 de validación bajo CC0 con 25 y nueve ejemplos nuevos, respectivamente. La ampliación cubre unidades, porcentajes, aritmética de varios pasos, lógica, depuración, hechos educativos, tablas y límites de lo que el asistente puede verificar. Incluye seis funciones nuevas de entrenamiento repartidas por igual entre Python, JavaScript y Kotlin. Hay 25 preguntas nuevas reservadas, incluidas seis funciones ejecutables y ocho operaciones matemáticas. Los 64 casos históricos detectan regresiones. La comprobación coteja enunciados normalizados y separa familias entre entrenamiento y validación. Se recalcularon 19 soluciones numéricas nuevas, se ejecutaron 15 funciones de referencia con vectores y se verificaron CSV, Markdown y JSON. Los nuevos textos, referencias de código y preguntas reservadas se ofrecen bajo CC0. La comprobación de contaminación cubre el corpus conocido del proyecto. [Ampliación](ampliacion.jsonl) · [Reserva](evaluacion.jsonl) · [Pruebas](test_datos.py) · [Corpus de origen](../../nanbeige/auditoria/DIAGNOSTICO.md) · [CC0](https://creativecommons.org/publicdomain/zero/1.0/legalcode.es).

AdamW con tasa 0,00005, semilla 42, rango 8, alfa 16 y acumulación de cuatro. Es un recorrido de hasta 38 actualizaciones. La comprobación de gradientes con los pesos oficiales ocurre antes de la primera actualización. Cada cuatro pasos se mide pérdida media por token supervisado. Tres validaciones consecutivas sin una mejora de 0,002 detienen el ajuste. Cada checkpoint guarda el adaptador, los estados del optimizador y aleatoriedad, el hash del orden de ejemplos y las huellas de los archivos. La restauración comprueba integridad y pérdida antes de seguir. Para reanudar conserva la versión de PyTorch y el tipo de GPU.

## Verificaciones y ejecución

Codex Cloud tiene PyTorch 2.14.1+cpu, cero GPUs CUDA visibles y cerca de 172 MiB libres en disco local. El script detectó esa condición antes de descargar los pesos. En CPU se ejecutó una actualización LoRA sobre pesos sintéticos con la clase real y ambos tipos de atención. La norma de gradiente del paso fue 0,5753. Los pesos congelados quedaron iguales, se restauró la pérdida exactamente, se verificó la fusión dentro de tolerancia BF16 y se generaron tokens con caché. El preflight sobre la configuración completa verificó por separado los nombres, tipos y dimensiones de los módulos. Las métricas sintéticas validan el mecanismo de entrenamiento.

Abre el cuaderno desde Android y elige una sesión de GPU gratuita con BF16 nativo. Se estiman 16 GiB de VRAM y 15 GB libres de disco local. Una L4 de 24 GiB es una opción cuando el proveedor la ofrece. Una T4 queda fuera de esta receta por carecer de BF16 nativo. El safetensors oficial pesa 4,55 GB. El cuaderno fija la revisión y guarda checkpoints e informes en tu Drive. QLoRA reduciría memoria de pesos, pero su ruta CUDA con bitsandbytes, los gradientes de la arquitectura híbrida y la fusión del adaptador siguen pendientes de validación. El primer piloto usa LoRA BF16. [Abrir Colab](https://colab.research.google.com/github/operador785b-star/Ai-android-local/blob/inferencia-local/training/qwen35/piloto/Colab.ipynb) · [Soporte NF4](https://huggingface.co/docs/transformers/quantization/bitsandbytes).

## Comparación y promoción

El cuaderno evalúa original y adaptador con la misma GPU, decodificación voraz, plantilla y presupuestos. Conserva los textos completos y retoma las respuestas registradas si el entorno coincide. La hoja ciega facilita revisar los cálculos desarrollados, código fallido y calidad en español. Se repite el original en GPU porque sus kernels pueden producir respuestas diferentes del archivo Linux.

El criterio del repositorio exige 95 % de pares evaluables por banco, ganar ocho puntos porcentuales en matemáticas y código sobre el conjunto, avanzar en la reserva y evitar pérdidas importantes de capacidades o formatos. El comparador enumera las regresiones y calcula la prueba pareada de signos. Con una sola semilla y una reserva de 25 casos, superar este filtro permite una confirmación independiente. La pérdida de validación solo elige el checkpoint que pasa a evaluación.

La revisión de llama.cpp utilizada por la app reconoce Qwen3_5ForConditionalGeneration. La fusión del adaptador efectivo, la conversión y la cuantización Q4_K_M se condicionan a evidencia de calidad. La ruta posterior debe verificar logits o salidas antes y después de fusionar, cotejar plantilla y tokens especiales, comprobar la huella del GGUF y probar el JNI. La verificación del Redmi incluirá compatibilidad de importación, memoria y tiempo al primer fragmento. [Conversor fijado](https://github.com/ggml-org/llama.cpp/blob/171527522610996f5f0acf12334e185156ca8f44/conversion/qwen.py).

**Estado.** El piloto con pesos oficiales, sus checkpoints, la comparación de calidad y el GGUF personalizado quedan pendientes de una GPU compatible. Conviene ejecutar un único piloto en ese entorno. Todavía falta evidencia para promover un modelo personalizado.

## Comandos de verificación

Usa Python 3.12 con las dependencias de requirements.txt, Node.js, Java y Kotlin CLI 2.0.20. El directorio pasado a preflight contiene config.json, tokenizer.json, tokenizer_config.json y chat_template.jinja del modelo oficial fijado. La prueba sintética puede ejecutarse con PyTorch CPU.

~~~bash
python training/qwen35/piloto/test_datos.py -v
python training/qwen35/piloto/preflight.py /ruta/a/metadatos-oficiales
# Los comandos siguientes requieren una GPU CUDA BF16.
python training/qwen35/piloto/entrenar.py /ruta/al/piloto
python training/qwen35/piloto/evaluar_pareja.py /ruta/al/piloto /ruta/a/evaluacion
python training/qwen35/piloto/comparar_piloto.py /ruta/a/evaluacion --hoja
~~~
