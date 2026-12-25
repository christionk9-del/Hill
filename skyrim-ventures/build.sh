#!/usr/bin/env bash
# Builds and tests the mod, then writes dist/SkyrimVentures.zip.
# Needs: .NET 10 SDK, Python 3, zip, and the Caprica Papyrus compiler
# (https://github.com/Orvid/Caprica). Point CAPRICA at its executable.
set -euo pipefail
cd "$(dirname "$0")"
: "${CAPRICA:?set CAPRICA to the path of the Caprica executable}"
rm -rf out && mkdir -p out/Scripts out/Source/Scripts dist
"$CAPRICA" -g skyrim -q -i build/stubs -i scripts -f build/stubs/flags.flg -o out/Scripts scripts
dotnet run --project build/plugin -- "$PWD/out/SkyrimVentures.esp"
cp scripts/*.psc out/Source/Scripts/
python3 -B tests/test_mod.py out/SkyrimVentures.esp out/Scripts checks
# Balance reports, run side by side
pids=()
for part in shares loans land caravan; do
  python3 -B tests/test_mod.py out/SkyrimVentures.esp out/Scripts "$part" > "out/$part.txt" & pids+=($!)
done
for pid in "${pids[@]}"; do wait "$pid"; done
cat out/shares.txt out/loans.txt out/land.txt out/caravan.txt
rm -f dist/SkyrimVentures.zip
(cd out && zip -qr ../dist/SkyrimVentures.zip SkyrimVentures.esp Scripts Source)
unzip -l dist/SkyrimVentures.zip
