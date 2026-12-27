#!/usr/bin/env bash
# Needs the same tools as ../skyrim-ventures/build.sh, and uses its test tools.
set -euo pipefail
cd "$(dirname "$0")"
: "${CAPRICA:?set CAPRICA to the path of the Caprica executable}"
rm -rf out && mkdir -p out/Scripts out/Source/Scripts dist
"$CAPRICA" -g skyrim -q -i build/stubs -i scripts -f build/stubs/flags.flg -o out/Scripts scripts
dotnet run --project build/plugin -- "$PWD/out/SkyrimRenown.esp"
cp scripts/*.psc out/Source/Scripts/
python3 -B tests/test_renown.py out/SkyrimRenown.esp out/Scripts
rm -f dist/SkyrimRenown.zip
(cd out && zip -qr ../dist/SkyrimRenown.zip SkyrimRenown.esp Scripts Source)
unzip -l dist/SkyrimRenown.zip
