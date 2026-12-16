#!/bin/bash
set -euo pipefail
umask 077

cd -- "$(dirname -- "$0")"
export OLLAMA_HOST=127.0.0.1:11434
archive=runtime/jev-live-evidence-20260918.tar.gz
mode=${1:-plumb}
plumb=plumb-bench:v5-q4-k-m-71c1c57
winnow=winnow-bench:12b-q4-k-m-aca6133
original=(strands-decider:2b-mxfp8 kev:0.8b-q8_0 pplx-decider-flash:4b-mxfp8)
compact=(strands-decider:2b-nvfp4 pplx-decider-flash:4b-nvfp4 kev:4b-q4_K_M)
larger=(kev:9b-q4_K_M d3:9b-nvfp4 autotrust-jev:9b-nvfp4)

case "$mode" in
    download|test|all)
        models=("${original[@]}" "$plumb" "${compact[@]}" "${larger[@]}" "$winnow")
        ;;
    test-without-winnow)
        models=("${original[@]}" "$plumb" "${compact[@]}" "${larger[@]}")
        ;;
    test-winnow)
        models=("$winnow")
        ;;
    plumb)
        models=("$plumb")
        ;;
    original)
        models=("${original[@]}")
        ;;
    compact)
        models=("${compact[@]}")
        ;;
    larger)
        models=("${larger[@]}" "$winnow")
        ;;
    *)
        echo "Usage: bash benchmark-4bit.sh [download|test|test-without-winnow|test-winnow|all|original|plumb|compact|larger]" >&2
        exit 2
        ;;
esac

install_gguf() (
    local model=$1 asset_dir="$PWD/runtime/$2" upstream=$3 gguf=$4 sha=$5
    local staging
    mkdir -p "$asset_dir"
    staging=$(mktemp -d "$asset_dir/import.XXXXXXXX")
    trap 'rm -f -- "$staging/$gguf" "$staging/Modelfile"; rmdir -- "$staging"' EXIT
    cd -- "$staging"
    if [[ ! -f "$asset_dir/$gguf" ]]; then
        curl --disable --fail --location --retry 3 --output "$gguf" "$upstream/$gguf"
        printf '%s  %s\n' "$sha" "$gguf" | shasum -a 256 -c -
        mv -f -- "$gguf" "$asset_dir/$gguf"
    else
        printf '%s  %s\n' "$sha" "$asset_dir/$gguf" | shasum -a 256 -c -
    fi
    ln -- "$asset_dir/$gguf" "$gguf"
    if [[ "$model" == "$plumb" ]]; then
        curl --disable --fail --silent --show-error --location --retry 3 --output Modelfile "$upstream/Modelfile"
        if [[ "$(awk '$1 == "FROM" || $1 == "ADAPTER" {print}' Modelfile)" != "FROM ./$gguf" ]]; then
            echo "The published Modelfile does not reference only the verified Q4 weights" >&2
            exit 1
        fi
    else
        printf 'FROM ./%s\nPARAMETER num_ctx 4096\n' "$gguf" > Modelfile
    fi
    ollama create "$model" -f Modelfile
)

if [[ "$mode" != download && ! -f "$archive" ]]; then
    echo "Missing benchmark archive at $archive" >&2
    exit 1
fi

ollama list >/dev/null
flags=()
missing=0
for model in "${models[@]}"; do
    if ollama show "$model" >/dev/null 2>&1; then
        printf 'Using installed model %s\n' "$model"
    elif [[ "$mode" == test* ]]; then
        printf 'Model missing: %s (run download first)\n' "$model" >&2
        missing=1
    elif [[ "$model" == "$plumb" ]]; then
        install_gguf "$model" plumb-4b-v5-71c1c57 \
            https://huggingface.co/crh225/plumb-4b-GGUF/resolve/71c1c57e523219124f7be9c486d475d19891185f \
            plumb-4b-v5-Q4_K_M.gguf d605acccbcf18e283d01f483fccfc9815335f6c46d1030a84e57acb34dae32c9
    elif [[ "$model" == "$winnow" ]]; then
        install_gguf "$model" winnow-12b-aca6133 \
            https://huggingface.co/Piotr1215/Winnow-12B-GGUF/resolve/aca6133c6ccd4d9796e0b51701487e2a50e07754 \
            Winnow-12B-Q4_K_M.gguf 90c1bcc54d26bc99207929d4be23b9a88dc3e944fe39e80ce8bf95225d516218
    else
        ollama pull "$model"
    fi
    case "$model" in
        "$plumb") flags+=(--plumb-model "$model") ;;
        "$winnow") flags+=(--winnow-model "$model") ;;
        *) flags+=(--ollama-model "$model") ;;
    esac
done

if [[ "$mode" == download ]]; then
    printf 'All %s benchmark builds are installed.\n' "${#models[@]}"
    exit 0
fi
if [[ "$missing" != 0 ]]; then
    exit 1
fi

run_dir=$(mktemp -d "$PWD/runtime/replay-4bit-$mode.XXXXXXXX")
python3 -B evaluate_laya.py "$archive" "$run_dir/results" "${flags[@]}"
printf 'Summary saved to %s\n' "$run_dir/results/summary.json"
