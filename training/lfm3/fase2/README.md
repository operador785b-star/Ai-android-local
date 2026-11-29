# Segunda fase supervisada de LFM3

El protocolo y las preguntas nuevas quedaron fijados en el commit 091e994 antes de ejecutar los dos ajustes. La referencia experimental es el adaptador del paso 6 sobre LiquidAI/LFM3-1.7B, revisión 1da06bec6a819da10b54c67e5c90972b46d81871. Los archivos de Android y el catálogo quedan fuera de este experimento. [Protocolo](PROTOCOLO.md) · [Resultados](INFORME.md).

## Datos y verificación

Los 28 ejemplos nuevos son originales de este proyecto y se ofrecen bajo [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/legalcode.es). Hay 12 de matemáticas, dos de lógica, cuatro de programación, tres de conocimientos, dos de JSON, uno de CSV, uno de Markdown, dos de instrucciones y uno de incertidumbre. Los datos incluyen la respuesta y, cuando procede, el resultado numérico, los vectores ejecutables o el contenido estructurado esperado. Las 21 preguntas nuevas de evaluación se ofrecen bajo la misma licencia. Los pesos y adaptadores se rigen por la licencia de Liquid AI incluida en los archivos. [Datos de entrenamiento](datos.jsonl) · [Evaluación nueva](nuevas.jsonl).

Se reutilizan los 23 pares antiguos para reducir el riesgo de olvido y los seis ejemplos de validación para medir pérdida. Los gradientes se calculan únicamente sobre respuestas de entrenamiento. Cada intervención ve 51 ejemplos una vez, en el mismo orden con semilla 42. Se comprueban solapamientos de preguntas normalizadas y etiquetas de familia con los bancos del proyecto. Hay habilidades compartidas deliberadamente, por ejemplo restar puntos porcentuales con contextos y cifras diferentes. Se desconoce la composición completa del preentrenamiento. Los bancos históricos se usaron para diagnosticar regresiones, por lo que el de 21 preguntas tiene especial interés como primera medición tras congelar el protocolo.

## Reproducir en CPU

El flujo público especifica Python 3.12, las versiones de PyTorch CPU, Transformers y PEFT, JDK 17 y el compilador Kotlin. Se necesita también Node en PATH. Utiliza los comandos siguientes desde la raíz del repositorio en ese entorno. La primera ejecución descarga el modelo BF16 y los adaptadores correspondientes. Cada candidato genera un archivo PEFT final y un registro con los pasos, gradientes, pérdida y huella de los pesos. La semilla fija el orden y el dropout. La aritmética BF16 puede variar entre procesadores. [Entorno y automatización](../../../.github/workflows/lfm3-fase2.yml).

~~~bash
python training/lfm3/fase2/test_fase2.py -v
bash training/lfm3/fase2/experimento.sh A /tmp/lfm3-ensayo-A
bash training/lfm3/fase2/experimento.sh B /tmp/lfm3-ensayo-B
python training/lfm3/fase2/comparar.py
python training/lfm3/fase2/ejecutables.py
~~~

Para evaluar únicamente original, paso 6 o paso 12, pasa original, paso6 o paso12 a experimento.sh. El script produce sus respuestas al banco nuevo. Los otros dos bancos ya tienen informes de esos tres estados en el directorio reports de la primera fase. Se puede fijar LFM_BASE a una copia local de los pesos originales. Se verifica su contenido antes de usarla.

## Recuperar un adaptador experimental

Los ZIP de este directorio contienen los tensores que cambiaron, la configuración PEFT, la licencia y el informe del entrenamiento. La restauración reconstruye el archivo completo sobre el paso 6 y compara su SHA-256 con el del modelo evaluado. El optimizador se inicializa de nuevo en esta fase. Estos archivos sirven para investigación con PEFT. [Paso 6 de referencia](https://raw.githubusercontent.com/operador785b-star/Ai-android-local/7ff466593f72911f3ded6e474bc5576031ff9462/LFM3-TRL-paso-06-adaptador.zip).

~~~bash
python training/lfm3/fase2/archivar.py restore paso6/adapter_model.safetensors training/lfm3/fase2/checkpoints/B.zip adaptador-B
~~~
