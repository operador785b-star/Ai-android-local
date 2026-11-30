# Qwen3.5-2B frente a Nanbeige 4.2 3B

Qwen3.5-2B es el candidato principal para futuras mejoras orientadas al Redmi por su menor memoria y latencia en las pruebas Linux del motor de la app. Igualó a Nanbeige en el total de programación y entregó el formato de solo código con más frecuencia. Nanbeige conserva ventaja en el banco de lógica, JavaScript y calidad de contenido en español. Las matemáticas requieren mejoras en ambos. No se ejecutó ningún ajuste.

## Banco de 64 enunciados

Se usó Qwen/Qwen3.5-2B oficial BF16 de la revisión 15852e8c16360a2fea060d615a32b45270f8a8fc. Se verificó la huella publicada de su safetensors. Se reutilizaron el banco, las rúbricas y el informe del Nanbeige original. Las dos plantillas renderizaron texto idéntico para los 64 prompts con el mismo mensaje de sistema y el prefijo think vacío. El SHA-256 del arreglo de textos renderizados en UTF-8 mediante json.dumps con ensure_ascii=False fue 37ae8c405880b6d373bbbb8b1a22a2a19787515de9c2086ce5345fd864bf76a7. Ambos usaron decodificación voraz, caché, cuatro hilos y los mismos topes por pregunta (320 o 384). La segmentación de tokens y el runtime de Transformers son propios de cada modelo. Qwen usa fin de turno y fin de texto como marcadores de parada. El flujo inicial terminó antes de generar debido a una aserción que exigía que ambos marcadores coincidieran. La ejecución corregida completó los 64 casos. [Banco](../nanbeige/definitiva/casos.jsonl) · [Informe original de Nanbeige](../nanbeige/definitiva/RESULTADOS.md) · [Ejecución Qwen](https://github.com/operador785b-star/Ai-android-local/actions/runs/46335449483).

| Capacidad | Qwen | Nanbeige original |
|---|---:|---:|
| Matemáticas | 1/20 | 1/20 |
| Código ejecutable | 13/18 | 13/18 |
| Python | 6/6 | 5/6 |
| JavaScript | 2/6 | 4/6 |
| Kotlin | 5/6 | 4/6 |
| Razonamiento lógico | 3/8 | 6/8 |
| Conocimientos | 6/6 | 4/6 |
| Contenido de tablas | 1/2 | 2/2 |
| Contenido JSON | 1/2 | 1/2 |
| Instrucciones exactas | 2/4 | 1/4 |
| Contenido y utilidad en español | 1/4 | 3/4 |

Los 64 pares fueron puntuables. Qwen llegó a un marcador de parada en 64/64 y Nanbeige en 61/64. La valoración de español usa una rúbrica breve de contenido y una sola revisión. Ambos fueron legibles en 4/4. El conjunto pequeño limita la precisión de las diferencias por categoría.

- Qwen calculó que se habían reunido 144 pesos a partir del 20 % faltante. En cambio, en el cable de 275 cm dio 15 cm tras cortar tramos completos de 40 cm. Nanbeige obtuvo 35 cm. Ambos confundieron 15 puntos porcentuales con un aumento relativo del 50 %.
- Qwen ganó los ejercicios de fórmula corregida en Python y saldo en Kotlin. Perdió dos de JavaScript. En uno usó división en vez de resto y en otro sumó filas y columnas en vez de añadir una fila completa. Pasó el criterio de formato de solo código en 18/18 frente a 2/18.
- Ambos fallaron el objeto con el campo remoto y el valor falso. Qwen emitió sintaxis JSON directa en 2/2 y un objeto directo que coincide con los datos pedidos. Nanbeige dio 1/2 en sintaxis directa y ningún objeto directo con el contenido correcto. El caso de tabla perdido por Qwen es un punto añadido a la unidad s.
- En lógica, Qwen contestó en el formato corto en 8/8 frente a 2/8. Falló al decidir el menor de tres elementos y al comparar el valor lógico de dos carteles. Para el vaso se mantuvo la adjudicación del banco original. Nanbeige explicó por qué «no roto» puede ser distinto de «intacto». Qwen dio NO sin explicar esa lectura. Omitir el ítem deja 5/7 frente a 3/7 a favor de Nanbeige.
- En español, Qwen propuso consultar al proveedor por un pago, pero afirmó poder confirmar que se realizó sin contar con una prueba. También explicó de manera imprecisa por qué aísla un abrigo seco. La diferencia en esos dos casos es de contenido, con cuatro respuestas comprensibles en cada modelo.

## Velocidad y memoria en Linux

Los tiempos BF16 se midieron dentro de generate, tras tokenizar y cargar el modelo. La tasa incluye el procesamiento inicial de cada prompt y usa los tokens propios de cada modelo. La memoria es el pico RSS del proceso. Los runners fueron distintos y el archivo de Nanbeige carece de modelo de CPU. Qwen también tendió a terminar con menos tokens. Estas diferencias impiden atribuir la reducción de tiempo solo a la arquitectura.

| Perfil BF16 | Casos | Mediana por respuesta | Mediana de tokens de salida | Tasa mediana efectiva | Pico RSS |
|---|---:|---:|---:|---:|---:|
| Qwen, Intel Xeon 6975P-C | 32 | 1,47 s | 6 | 4,07 t/s | 4,56 GiB |
| Qwen, AMD EPYC 7763 | 32 | 17,89 s | 8 | 0,48 t/s | 4,34 GiB |
| Nanbeige, runners archivados | 64 | 62,83 s | 31,5 | 1,02 t/s | 8,86 GiB |

La medición archivada Q4_K_M sí enfrenta a ambos en el mismo banco JNI de diez casos, con dos hilos y contexto solicitado de 2.048. Es un ensayo Linux x86-64 del motor local. El archivo de catálogo de Qwen ocupa 1,28 GB y el de Nanbeige 2,68 GB. La inferencia BF16 de Qwen carga además los pesos visuales del checkpoint, aunque la evaluación es textual. [Qwen JNI](../../evaluation/results/qwen35.json) · [Nanbeige JNI](../../evaluation/results/nanbeige.json) · [Condiciones del ensayo](../../docs/fase-inferencia.md).

| Q4_K_M archivado | Primer fragmento mediano | Decodificación mediana | Pico RSS |
|---|---:|---:|---:|
| Qwen | 2,63 s | 15,47 t/s | 1,85 GiB |
| Nanbeige | 8,41 s | 4,93 t/s | 2,92 GiB |

La confirmación en el Redmi requiere ARM64, el GGUF elegido y el mismo perfil bajo temperatura y memoria comparables. Linux aporta evidencia sobre la dirección del coste. La velocidad absoluta, la batería y la estabilidad térmica del teléfono siguen sin medirse en esta fase.

## Reproducción

Con Python 3.12, Node y Kotlin CLI 2.0.20, el comparador reutiliza el banco congelado y el evaluador de Nanbeige. Los informes de Qwen conservan las 64 respuestas, parámetros, CPU, tokens y tiempos. El flujo de evaluación fija las dependencias y ejecuta cuatro partes con el mismo modelo. [Comparación por pregunta](resultados/comparacion.json) · [Respuestas completas](resultados) · [Adjudicaciones](revision.json) · [Flujo](../../.github/workflows/qwen35-evaluar.yml).

~~~bash
python training/qwen35/comparar_qwen.py training/qwen35/resultados
~~~
