# Adaptador experimental de la última capa

IA Local Android modificó los pesos de LiquidAI/LFM3-1.7B, revisión 1da06bec6a819da10b54c67e5c90972b46d81871, mediante SFT con LoRA de rango 4 en la proyección w2 de la última capa. Este directorio contiene las matrices del adaptador y el estado de AdamW del paso 23. Se distribuye con la licencia LFM Open License v1.0. El modelo base se descarga por separado.

El script smoke.py acepta este directorio en --resume. Los resultados detallan los 23 ejemplos, 38.912 parámetros entrenables, gradientes por actualización y validación. El adaptador se entrenó dos veces en CPU con la misma huella final. Es un checkpoint para PEFT.
