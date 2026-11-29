# Nanbeige 4.2 · piloto LoRA

La auditoría posterior compara ambos pesos con preguntas más explícitas y un presupuesto de 384 tokens. [Diagnóstico y corpus propuesto](auditoria/DIAGNOSTICO.md).

GitHub Actions cargó los dos safetensors originales BF16, comprobó las huellas y ejecutó NanbeigeForCausalLM con Transformers 4.45.1. El conversor fijado por la app reconoció 201 tensores y dos pasadas en modo de inspección. La prueba sintética independiente guardó, restauró y fusionó un adaptador con PEFT 0.13.2. La fusión se comparó dentro de la tolerancia BF16. QLoRA y la carga de un derivado en el Redmi siguen pendientes. [Ejecución](https://github.com/operador785b-star/Ai-android-local/actions/runs/46306099937) · [Registro de conversión](resultados/conversion.log) · [Prueba de integración](resultados/integracion-sintetica.json).

El piloto supervisó respuestas de 23 ejemplos y completó seis actualizaciones sobre q_proj y down_proj de la capa física 21. Los gradientes antes del recorte estuvieron entre 0,211 y 0,937. La pérdida media de los seis ejemplos de validación pasó de 2,9351 a 2,9214. La evaluación recargó el checkpoint guardado antes de generar. Se archivaron el optimizador, el adaptador, la licencia y las huellas en un ZIP de investigación. [Registro de entrenamiento](resultados/training.json) · [Checkpoint PEFT](resultados/adaptador-piloto.zip).

## Banco fijo de 18 casos

| Criterio | Original BF16 | Piloto BF16 |
|---|---:|---:|
| Matemáticas con un resultado final correcto | 0/6 | 0/6 |
| Programación ejecutable | 1/3 | 1/3 |
| Conocimientos | 1/2 | 1/2 |
| Lógica | 0/2 | 0/2 |
| Seguimiento de instrucciones | 0/1 | 0/1 |
| Español, utilidad | 1/1 | 1/1 |
| Español, fluidez del texto entregado | 1/1 | 0/1 |
| JSON válido sin envoltorio | 0/1 | 0/1 |
| JSON con contenido correcto | 1/1 | 1/1 |
| CSV con escapado correcto | 0/1 | 0/1 |
| Markdown con columnas y texto pedidos | 0/1 | 0/1 |

Las seis matemáticas llegaron al límite de 75 tokens sin un resultado final en ambas variantes. En programación, ambas corregieron el conteo inclusivo en Python. Los fragmentos JavaScript y Kotlin se cortaron, y el piloto escribió suberante en lugar de sobrante en Kotlin. Ambos acertaron el amperímetro a pesar de la falta ortográfica «Ampímetro». Confundieron latitud cero con Greenwich y dieron una descripción contradictoria del ecuador. En español, ambas respuestas sugirieron verificar la copia antes de borrar. El piloto dejó la segunda frase a medias. Ambas variantes omitieron el formato exigido en el ejercicio de mayúsculas y orden.

El JSON contenía exactamente cero y null en el orden correcto dentro de una cerca Markdown. La tabla entregó las filas solicitadas y cambió el uso de mayúsculas de los encabezados. El CSV usó barras invertidas para las comillas internas. Para un CSV estándar se deben duplicar. En el banco fijo variaron cinco respuestas y no hubo ganancias según los criterios de corrección. [Original completo](resultados/baseline.json) · [Piloto completo](resultados/pilot.json) · [Veredictos por pregunta](resultados/comparacion.json).

## Control de longitud y decisión

Repetimos únicamente las seis preguntas matemáticas y los dos programas que se habían cortado. Las entradas, los pesos y la decodificación fueron los mismos. El presupuesto subió a 192 tokens y no hubo entrenamiento adicional. En ambos modelos las ocho salidas alcanzaron el límite. Aun así, los dos escribieron explícitamente el cálculo correcto de 765 ml. El resultado fue **1/6 en matemáticas y 0/2 en programación** para original y piloto. [Ejecución de control](https://github.com/operador785b-star/Ai-android-local/actions/runs/46308254430) · [Respuestas completas y veredictos](resultados/control).

Los dos usaron 1.024 MB por GB aun cuando la pregunta especificaba unidades decimales. En el problema de las insignias, ambos interpretaron que quedaban personas sin repartir y cambiaron la incógnita. Los dos borradores JavaScript devolvieron otra función en lugar del desnivel numérico. En Kotlin, ambos calcularon el módulo correcto, pero declararon sobrantes y sueltos respectivamente. El nombre exigido, sobrante, forma parte de la interfaz de la función. La respuesta sobre fracciones mostró conversiones parciales a veinticuatroavos y se cortó antes de calcular la parte restante.

**Recomiendo detener esta receta de ajuste y conservar Nanbeige del catálogo para Android.** La pérdida bajó en validación, pero el piloto no ganó casos matemáticos ni de programación. Hubo una pérdida de fluidez por truncamiento en la única tarea de español. Los dos presupuestos aportan evidencia sobre el comportamiento con salida limitada. La muestra y una sola semilla no permiten estimar cambios generales pequeños. El checkpoint queda disponible para reproducir los resultados. La exportación, la cuantización y la prueba en el teléfono quedan reservadas para un candidato con evidencia de mejora.

Se ejecutaron ocho pruebas automatizadas de oráculos y comparadores, una prueba de integración con el tokenizer oficial y una red sintética, la conversión sintética con lectura de metadatos, la inspección de las formas de los pesos oficiales y las dos ejecuciones de inferencia con pesos reales. El ajuste se hizo en CPU Linux. Las marcas de tiempo y picos RSS incluidos en los archivos describen ese entorno.
