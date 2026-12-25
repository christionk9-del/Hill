#!/usr/bin/env bash
# Needs the same tools as ../skyrim-ventures/build.sh. Only reads from that folder.
set -euo pipefail
cd "$(dirname "$0")"
: "${CAPRICA:?set CAPRICA to the path of the Caprica executable}"
rm -rf out && mkdir -p out/Scripts out/Source/Scripts out/ventures dist
"$CAPRICA" -g skyrim -q -i build/stubs -i ../skyrim-ventures/scripts -f build/stubs/flags.flg -o out/Scripts scripts
dotnet run --project build/plugin -- "$PWD/out/PlainsFarm.esp"
cp scripts/*.psc out/Source/Scripts/
unzip -qo ../skyrim-ventures/dist/SkyrimVentures.zip -d out/ventures
python3 -B tests/test_farm.py out/PlainsFarm.esp out/Scripts out/ventures/Scripts
rm -f dist/PlainsFarm-starter.zip
cp GUIDE.md out/PlainsFarm-GUIDE.md
(cd out && zip -qr ../dist/PlainsFarm-starter.zip PlainsFarm.esp Scripts Source PlainsFarm-GUIDE.md)
unzip -l dist/PlainsFarm-starter.zip
