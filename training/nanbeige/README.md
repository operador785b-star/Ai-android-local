# Nanbeige 4.2 3B para IA Local Android

[Resultados y decisión para Android](RESULTADOS.md).

El piloto parte de los pesos instruct oficiales de Nanbeige, revisión b82e54bd609793562a75cbf9337970a93369eab5. La ficha declara Apache 2.0 y el código oficial contiene avisos Apache. La revisión contiene dos safetensors BF16 que suman 8.339.624.720 bytes, unos 7,77 GiB. El índice describe 4.169.800.704 valores BF16 incluidos embeddings y salida. La denominación de 3B se refiere a los parámetros sin embeddings. La arquitectura registra 22 capas físicas, dos pasadas, 48 cabezas de consulta y 8 de clave/valor. [Ficha oficial y pesos](https://huggingface.co/Nanbeige/Nanbeige4.2-3B/tree/b82e54bd609793562a75cbf9337970a93369eab5).

La referencia usa el LlamaTokenizer lento documentado por Nanbeige. El cargador comprueba los identificadores de inicio y fin, la plantilla de asistente y la huella de los archivos con la revisión fijada. La generación usa el prefijo de razonamiento vacío del perfil Nanbeige de la aplicación y añade el texto de sistema en español de este ensayo. La decodificación voraz y los presupuestos por caso se fijan para comparar. El contexto máximo publicado es 262.144 tokens. Para el teléfono importa el contexto efectivo asignado por el motor y la RAM disponible para Android, los pesos y la caché de ambas pasadas. [Plantilla oficial](https://huggingface.co/Nanbeige/Nanbeige4.2-3B/blob/b82e54bd609793562a75cbf9337970a93369eab5/tokenizer_config.json) · [Diagnóstico del motor en el proyecto](../../docs/rendimiento-android.md).

El conversor llama.cpp del proyecto reconoce NanbeigeForCausalLM y escribe la cantidad de pasadas en GGUF. El GGUF Q4_K_M del catálogo pesa 2.684.023.968 bytes. En un ensayo anterior, el JNI del repositorio lo cargó en Linux x86-64 y obtuvo 8/10 en el banco inicial. Se reutiliza ese ensayo para evitar repetir una compilación del JNI. La versión fijada del motor reserva una posición de caché por capa lógica. Con dos pasadas de 22 capas, 8 cabezas KV de 128 valores y K/V en FP16, el cálculo teórico es 88 MiB a 512 tokens y 352 MiB a 2.048. Hay que sumar pesos, buffers y Android. El modelo de entrenamiento parte del original oficial y el del catálogo es una conversión comunitaria. Las pruebas son distintas. [Conversor fijado](https://github.com/ggml-org/llama.cpp/blob/171527522610996f5f0acf12334e185156ca8f44/conversion/nanbeige.py) · [Evidencia JNI existente](../../evaluation/results/nanbeige.json).

## Datos y criterio previo

Se reutilizan 18 ejemplos de foco y cinco de repetición, con seis para validación. Los 23 pares incluyen siete de matemáticas, cinco ejercicios ejecutables de depuración o código, además de ejemplos de conocimiento, planificación algorítmica, límites de acceso, instrucciones, JSON y tablas. Se supervisan solamente los tokens de la respuesta y su final. Se congelaron 18 tareas independientes antes de lanzar el ajuste. Los ejemplos son originales del proyecto bajo CC0 1.0. Se comprueban las particiones por enunciado normalizado. [Entrenamiento y oráculos](../lfm3/fase3/foco.jsonl) · [Preguntas reservadas](reserva.jsonl).

El piloto aplica LoRA de rango 4 a q_proj y down_proj de la capa física final. Conserva los pesos BF16 fijos y usa AdamW con tasa 0,0001, semilla 42, acumulación de cuatro y un recorrido por los 23 pares. El ajuste se aplica cada vez que la arquitectura usa esa capa en las dos pasadas. La hipótesis es que un ajuste pequeño sobre ejemplos verificables puede ganar aciertos matemáticos o de código conservando las demás tareas. Se exige una ganancia en al menos una de esas capacidades, sin pérdidas en las preguntas de matemáticas y programación que el original resuelve, y se revisan también hechos, español y formatos. El banco es un filtro exploratorio. Para recomendar un modelo superior en Android haría falta confirmar cualquier señal sobre un conjunto nuevo y con el motor del dispositivo.

## Reproducción

En Linux usa Python 3.12, Node, JDK 17 y Kotlin CLI 2.0.20. El runner CPU público usa PyTorch 2.14.1+cpu, Transformers 4.45.1 y PEFT 0.13.2. El flujo ejecuta el conversor en modo de inspección antes de abrir la evaluación. Cada fase completa su propio informe, con las respuestas textuales sin modificar. Una GPU con soporte BF16 y 16 GB de VRAM es un punto de partida estimado para esta receta mínima. La CPU de Codex en esta sesión tiene un límite de RAM de 8 GiB y cerca de 200 MiB libres en disco. GitHub Actions proporciona el entorno de ejecución separado. QLoRA con bitsandbytes requeriría comprobar en GPU el reemplazo de las proyecciones, el gradiente y la fusión de esta arquitectura personalizada. [Flujo CPU](../../.github/workflows/nanbeige-piloto.yml).

~~~bash
python -m pip install 'torch==2.14.1+cpu' --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r training/nanbeige/requirements.txt
python -m pip check
python training/nanbeige/test_comparar.py
python training/nanbeige/compatibilidad.py
scripts/fetch-llama.sh
BASE="$(python training/nanbeige/modelo.py --weights)"
python vendor/llama.cpp/convert_hf_to_gguf.py "$BASE" --outtype bf16 --dry-run
python training/nanbeige/piloto.py baseline resultados-nanbeige
python training/nanbeige/piloto.py pilot resultados-nanbeige
python training/nanbeige/comparar.py resultados-nanbeige --hoja
python training/nanbeige/comparar.py resultados-nanbeige
~~~

Con una instalación CUDA de PyTorch compatible se puede indicar --device cuda en las dos llamadas de evaluación. La hoja muestra respuestas sin identidad de variante para adjudicar resultados numéricos con explicación, hechos, lógica y español. El comparador ejecuta el código usando un subconjunto de funciones aritméticas acotado y desglosa sintaxis JSON, contenido y CSV estricto. La prueba con una red reducida de pesos sintéticos comprueba el ciclo de PEFT y el tokenizer, independiente de la calidad del modelo real. Los ZIP de entrenamiento requieren los pesos oficiales para usarlos con PEFT.
