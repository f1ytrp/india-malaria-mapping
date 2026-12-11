#!/usr/bin/env bash
# Run this in a normal desktop terminal.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
if ! command -v pacman >/dev/null; then
    echo 'This installer requires Arch Linux or an Arch-based distribution.' >&2
    exit 1
fi
packages=(qgis python-pandas python-scipy python-openpyxl python-geopandas python-matplotlib)
echo "Install packages: ${packages[*]}"
echo 'This also updates the installed Arch system to keep library versions compatible.'
sudo pacman -Syu --needed "${packages[@]}"
/usr/bin/python scripts/check_runtime.py
