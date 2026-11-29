#!/usr/bin/env bash
set -euo pipefail
variant=$1
out=$2
mkdir -p "$out"
root=training/lfm3
phase=$root/fase2
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
optional=()
if [[ -n ${LFM_BASE:-} ]]; then optional+=(--base-local "$LFM_BASE"); fi
adapter=()
case "$variant" in
    A|B|paso6)
        curl -fsSL --retry 3 'https://raw.githubusercontent.com/operador785b-star/Ai-android-local/7ff466593f72911f3ded6e474bc5576031ff9462/LFM3-TRL-paso-06-adaptador.zip' -o "$temp/ref.zip"
        echo "ee3e391c82a6e4f036601c0d2684ee6e85ff5d01d655a5ba37f1c0a0b473c163  $temp/ref.zip" | sha256sum -c
        unzip -q "$temp/ref.zip" -d "$temp/ref"
        adapter=(--adapter "$temp/ref")
        if [[ $variant != paso6 ]]; then
            python "$phase/entrenar.py" "$variant" "$temp/ref" "$out/adapter" "${optional[@]}"
            cp "$temp/ref/LICENSE" "$out/adapter/"
            adapter=(--adapter "$out/adapter")
        fi
        ;;
    paso12)
        curl -fsSL --retry 3 'https://github.com/operador785b-star/Ai-android-local/releases/download/lfm3-sft-piloto-01/LFM3-1.7B-SFT-TRL-piloto-01.zip' -o "$temp/ref.zip"
        echo "7b5cddefba87aa4aeb700abf0a15dab7ecc6eaf797b12702d337e73e56b3c214  $temp/ref.zip" | sha256sum -c
        unzip -q "$temp/ref.zip" 'adapter/*' -d "$temp"
        adapter=(--adapter "$temp/adapter")
        ;;
    original) ;;
    *) exit 2 ;;
esac
python "$root/assess.py" "$out/nuevas.json" --cases "$phase/nuevas.jsonl" "${optional[@]}" "${adapter[@]}"
if [[ $variant == A || $variant == B ]]; then
    python "$root/assess.py" "$out/historico.json" --cases "$root/holdout.jsonl" "${optional[@]}" "${adapter[@]}"
    python "$root/assess.py" "$out/transferencia.json" --cases "$root/transferencia-es.jsonl" "${optional[@]}" "${adapter[@]}"
fi
