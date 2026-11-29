# Entrenar LFM3 para IA Local Android

La fase 0.5.0 usa los pesos entrenables BF16 de LiquidAI/LFM3-1.7B. La app admite varios GGUF en paralelo y calcula la huella al importarlos. Las versiones de entrenamiento y las entregas instalables se identifican por separado. [Abrir el cuaderno en Colab desde el móvil](https://colab.research.google.com/github/operador785b-star/Ai-android-local/blob/inferencia-local/training/lfm3/colab.ipynb) · [Datos y rúbricas](DATOS.md) · [Resultados y decisión para el Redmi](RESULTADOS.md).

La segunda fase compara dos continuaciones del adaptador del paso 6 con el original y los dos checkpoints anteriores. [Datos, ensayos y resultados de la segunda fase](fase2/README.md).

## Modelo y receta

Se fijó la revisión `1da06bec6a819da10b54c67e5c90972b46d81871`. La descarga del safetensors original ocupa 3.457.635.448 bytes. El cargador comprueba la huella de los pesos, código remoto, licencia, tokenizer y plantilla antes de abrir el modelo. Lfm3ForCausalLM tiene 24 capas que combinan convoluciones cortas, atención por ventana y atención completa. El tokenizer tiene 128.000 entradas. La plantilla oficial usa un turno de asistente con razonamiento explícito desactivado, igual que el chat de la app. Se enmascara el prompt durante el ajuste.

La receta TRL de Liquid AI identifica nueve proyecciones para LoRA. El piloto amplio usa rango 16, alpha 32 y dropout 0,05 con SFT sobre completaciones supervisadas. La prueba pequeña usa rango 4 en la proyección w2 de la última capa para poder comprobar el optimizador y su restauración con pocos recursos. [Modelo y código originales](https://huggingface.co/LiquidAI/LFM3-1.7B/tree/1da06bec6a819da10b54c67e5c90972b46d81871) · [Receta oficial TRL](https://github.com/Liquid4All/cookbook/blob/458b34a687afe0bd4d35da631739e84028e0ed9a/finetuning/notebooks/lfm3_sft_with_trl.ipynb).

La LFM Open License v1.0 permite crear derivados bajo sus condiciones. La redistribución exige entregar la licencia, identificar modificaciones y conservar las atribuciones aplicables. La sección 5 establece condiciones comerciales vinculadas al umbral anual de diez millones de dólares. Los ejemplos del proyecto tienen una licencia separada, CC0. [Texto de la licencia de los pesos](https://huggingface.co/LiquidAI/LFM3-1.7B/blob/1da06bec6a819da10b54c67e5c90972b46d81871/LICENSE).

## Ejecución reproducible

El cuaderno prepara un entorno aislado, guarda checkpoints en Drive y puede retomarlos después de una desconexión. Para una GPU, el objetivo inicial es una T4 de 16 GB con FP16 o una L4 de 24 GB con BF16. Estas cifras son estimaciones. La receta usa lote 1, longitud máxima 512 y registra el pico CUDA real. Reserva aproximadamente 20 GB de disco para dependencias, pesos y conversión. En Linux usa Python 3.12, Node, JDK y Kotlin CLI 2.0.20.

```bash
python3 -m venv .venv-lfm3
source .venv-lfm3/bin/activate
python -m pip install -r training/lfm3/requirements-gpu.txt
python -m pip check
python training/lfm3/corpus.py
python -m unittest discover -s training/lfm3
python training/lfm3/sft.py training/runs/trl-smoke
python training/lfm3/sft.py training/runs/trl-pilot --pilot
```

Para reanudar, usa el mismo directorio y los mismos argumentos y añade `--resume training/runs/trl-pilot/checkpoint-6` sustituyendo el número por un checkpoint completo de tu ejecución. En CPU x86-64 con soporte BF16 instala primero `torch==2.14.1+cpu` desde el índice de PyTorch CPU y añade `--device cpu` al script. Todos los cargadores aceptan `--base-local` con la revisión íntegra y pueden ejecutarse con `HF_HUB_OFFLINE=1` después de la descarga.

La prueba supervisada pequeña y su continuación se reproducen con:

```bash
python training/lfm3/smoke.py --output training/runs/cpu-small --steps 1
python training/lfm3/smoke.py --output training/runs/cpu-small --steps 2 --resume training/runs/cpu-small/step-001
python training/lfm3/smoke.py --output training/runs/cpu-small --steps 23 --checkpoint-every 8 --resume training/runs/cpu-small/step-002
python training/lfm3/select_checkpoint.py training/runs/cpu-small
```

QLoRA requeriría ensayar NF4, bitsandbytes y la equivalencia de la fusión para esta arquitectura. DPO requiere pares de preferencias en español revisados. GRPO requiere una recompensa verificable y suficiente cómputo para muestrear grupos. La primera fase usa SFT y LoRA.

## Evaluación y entrega en Android

```bash
python training/lfm3/assess.py training/runs/base.json --device cuda
python training/lfm3/assess.py training/runs/candidato.json --device cuda --adapter training/runs/trl-pilot/adapter
python training/lfm3/compare.py training/runs/base.json training/runs/candidato.json
python training/lfm3/merge.py training/runs/trl-pilot/adapter training/runs/base.json training/runs/candidato.json training/runs/merged
```

La fusión comprueba la identidad del adaptador y requiere más aciertos globales sin retroceso neto en ninguna categoría. La revisión cualitativa debe examinar también los casos individuales, contenido numérico aunque falle el formato, claridad y posibles invenciones. Los informes de Transformers usan decodificación voraz. El banco JNI emplea los parámetros de la app, semilla fija, 2 hilos y contexto 2048.

Para un candidato que supere la comparación, usa el entorno de entrenamiento con el tokenizer de Transformers 5.20.2, JDK, CMake y compilador C++. El script comprueba el tipo Q4_K_M, tablas del tokenizer y plantilla, prueba ambos GGUF con el JNI del proyecto y guarda la huella de la descarga.

```bash
scripts/fetch-llama.sh
python -m pip install -r training/lfm3/requirements-conversion.txt
training/lfm3/android.sh training/runs/merged /ruta/LFM3-1.7B-Q4_K_M.gguf training/runs/build-gguf training/runs/android-candidato
```

En el Redmi, importa el GGUF aceptado desde **Modelos locales → Importar GGUF** y dale un nombre propio. El original y el candidato se almacenan por huellas distintas. Repite las mismas preguntas en modo avión, primero en frío y después en tres turnos consecutivos por modelo, con el mismo límite de salida. Compara primer token, tokens/s, pico RSS y cancelaciones en **Ajustes → Diagnóstico local**. La asignación de la primera versión estable de los pesos depende de la evaluación cuantizada y de esta prueba en el teléfono.

## Checkpoint disponible

El piloto SFT con TRL terminó doce actualizaciones en CPU. El ZIP experimental incluye el adaptador PEFT, estado del optimizador, scheduler, estado aleatorio, métricas y licencia. Se verificó su descarga pública íntegra. El archivo es para reproducir el entrenamiento. [Descargar el checkpoint de investigación](https://github.com/operador785b-star/Ai-android-local/releases/download/lfm3-sft-piloto-01/LFM3-1.7B-SFT-TRL-piloto-01.zip) · [Métricas reales](reports/trl-training.json).
