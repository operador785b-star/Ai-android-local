#!/usr/bin/env bash
set -euo pipefail
model=$1
out=$2
p=training/lfm3
t=$(mktemp -d)
trap 'rm -rf "$t"' EXIT
mkdir -p "$out"
args=()
if [[ $model == paso12 ]]; then
    curl -fsSL --retry 3 'https://github.com/operador785b-star/Ai-android-local/releases/download/lfm3-sft-piloto-01/LFM3-1.7B-SFT-TRL-piloto-01.zip' -o "$t/ref.zip"
    echo "7b5cddefba87aa4aeb700abf0a15dab7ecc6eaf797b12702d337e73e56b3c214  $t/ref.zip" | sha256sum -c
    unzip -q "$t/ref.zip" 'adapter/*' -d "$t"
    args=(--adapter "$t/adapter")
elif [[ $model != original ]]; then
    curl -fsSL --retry 3 'https://raw.githubusercontent.com/operador785b-star/Ai-android-local/7ff466593f72911f3ded6e474bc5576031ff9462/LFM3-TRL-paso-06-adaptador.zip' -o "$t/ref.zip"
    echo "ee3e391c82a6e4f036601c0d2684ee6e85ff5d01d655a5ba37f1c0a0b473c163  $t/ref.zip" | sha256sum -c
    unzip -q "$t/ref.zip" -d "$t/ref"
    args=(--adapter "$t/ref")
    case "$model" in
        A|B) python "$p/fase2/archivar.py" restore "$t/ref/adapter_model.safetensors" "$p/fase2/checkpoints/$model.zip" "$t/adapter"; args=(--adapter "$t/adapter");;
        paso6) ;;
        C|D|E|F)
            python "$p/fase3/entrenar.py" "$model" "$t/ref" "$t/adapter"
            cp "$t/ref/LICENSE" "$t/adapter/"
            python "$p/fase2/archivar.py" pack "$t/ref/adapter_model.safetensors" "$t/adapter" "$out/$model.zip"
            cp "$t/adapter/training.json" "$out/"
            args=(--adapter "$t/adapter");;
        *) exit 2;;
    esac
fi
python "$p/assess.py" "$out/reserva.json" --cases "$p/fase3/reserva.jsonl" "${args[@]}"
if [[ $model =~ ^[CDEF]$ ]]; then
    for pair in historico:holdout transferencia:transferencia-es nuevas:fase2/nuevas; do
        python "$p/assess.py" "$out/${pair%:*}.json" --cases "$p/${pair#*:}.jsonl" "${args[@]}"
    done
fi
