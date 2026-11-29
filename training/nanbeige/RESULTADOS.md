# Nanbeige 4.2 · piloto LoRA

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
