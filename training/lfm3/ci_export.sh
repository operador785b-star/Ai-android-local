#!/usr/bin/env bash
# Executed only for a reviewed candidate in the public repository. Store the report even if it regresses.
set -euo pipefail
cd "$(dirname "$0")/../.."
work=$(mktemp -d "$RUNNER_TEMP/lfm3-export.XXXXXX")
candidate=training/lfm3/candidates/trl-01.json
echo "$(jq -er .suite_sha256 "$candidate")  training/lfm3/holdout.jsonl" | sha256sum -c
zip_name=LFM3-1.7B-SFT-TRL-piloto-01.zip
gh release download lfm3-sft-piloto-01 -p "$zip_name" -D "$work"
echo "$(jq -er .checkpoint_zip_sha256 "$candidate")  $work/$zip_name" | sha256sum -c
unzip -q "$work/$zip_name" 'adapter/*' -d "$work"
echo "$(jq -er .adapter_sha256 "$candidate")  $work/adapter/adapter_model.safetensors" | sha256sum -c
rm "$work/$zip_name"
python training/lfm3/assess.py "$work/base-bf16.json"
python training/lfm3/assess.py "$work/trl-bf16.json" --adapter "$work/adapter"
python training/lfm3/compare.py "$work/base-bf16.json" "$work/trl-bf16.json" > "$work/paired-bf16.json"
(cd "$work" && zip -q informe-bf16-trl-01.zip base-bf16.json trl-bf16.json paired-bf16.json)
gh release upload lfm3-sft-piloto-01 "$work/informe-bf16-trl-01.zip" --repo "$GITHUB_REPOSITORY" --clobber
if ! jq -e '.advances_to_manual_review' "$work/paired-bf16.json" > /dev/null; then
    echo "El candidato no superó la comparación BF16."
    exit 0
fi
python training/lfm3/merge.py "$work/adapter" "$work/base-bf16.json" "$work/trl-bf16.json" "$work/merged"
# The temporary Hub cache is private to this job. The merged copy now contains all tensors.
test "$HF_HOME" = "$RUNNER_TEMP/hf-lfm3"
rm -rf -- "$HF_HOME"
curl -fL --retry 3 'https://huggingface.co/LiquidAI/LFM3-1.7B-GGUF/resolve/cd0c74c575b5c416f3011b5b4c298077f26ca8c2/LFM3-1.7B-Q4_K_M.gguf' -o "$work/original.gguf"
bash training/lfm3/android.sh "$work/merged" "$work/original.gguf" "$work/build" "$work/android"
cd "$work/android"
zip -q "$work/informe-android-trl-01.zip" original.json candidate.json comparison.json export-manifest.json llama-revision.txt SHA256SUMS
gh release upload lfm3-sft-piloto-01 "$work/informe-android-trl-01.zip" --repo "$GITHUB_REPOSITORY" --clobber
if ! jq -e '.advances_to_manual_review' comparison.json > /dev/null; then
    echo "El Q4 no supera el criterio por categoría. El informe está disponible con el checkpoint."
    exit 0
fi
# The release is deliberately a preview for device testing. The original stays selected in the app.
model=IA-Local-LFM3-1.7B-Q4_K_M.gguf
zip -q -1 "$work/IA-Local-LFM3-TRL-01-Q4_K_M.zip" "$model" SHA256SUMS LICENSE NOTICE.txt comparison.json export-manifest.json
cat > "$work/notas.md" <<'NOTES'
Modelo experimental para probar en IA Local Android. El ZIP contiene el GGUF, su licencia, el SHA-256 y la comparación con el original. Extrae el ZIP y selecciona el GGUF en **Modelos locales → Importar GGUF**. Puedes alternar con Liquid AI LFM3-1.7B. El motor JNI se comprobó en Linux. La velocidad, la memoria y la estabilidad en el Redmi requieren medición en el teléfono.
NOTES
tag=lfm3-android-prueba-01
gh release create "$tag" "$work/IA-Local-LFM3-TRL-01-Q4_K_M.zip" SHA256SUMS \
    --repo "$GITHUB_REPOSITORY" --prerelease --target "$GITHUB_SHA" \
    --title 'IA Local LFM3 · candidato Q4_K_M para Android' --notes-file "$work/notas.md"
