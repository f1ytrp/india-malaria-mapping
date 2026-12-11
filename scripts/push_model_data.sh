#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
expected='https://github.com/f1ytrp/india-mosquito-mapping.git'
[[ "$(git remote get-url origin)" == "$expected" ]] || {
    echo 'Origin does not match the project repository. Stopping.' >&2; exit 1;
}
[[ "$(git branch --show-current)" == main ]] || {
    echo 'Run this from main.' >&2; exit 1;
}
python scripts/model_data.py pack
paths=(scripts/model_data.py scripts/push_model_data.sh tests/test_model_data.py tests/check_qgis_atlas.py data/model_data.json README.md RUNNING.md VERSION_CONTROL.md .gitignore scripts/run_baseline.py scripts/build_qgis_atlas.py scripts/multi-state/state_config.py scripts/multi-state/qgis_apply_weights.py maps/interactive)
git add -- "${paths[@]}"
if ! git diff --cached --quiet -- "${paths[@]}"; then
    git commit --only -m 'Update model data tools and six-state QGIS atlas' -- "${paths[@]}"
fi
git push origin main
python scripts/model_data.py publish
