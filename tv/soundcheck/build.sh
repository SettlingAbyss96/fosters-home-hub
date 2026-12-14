#!/usr/bin/env bash
# Builds the sound check app into build/soundcheck.apk, on the Hub. tools/tv-soundcheck.sh runs it.
# Same road as the keeper (../keeper/build.sh): javac against the stand-ins in stubs/, D8, aapt,
# zipalign and the Hub's own signing key, so no Android SDK.
set -euo pipefail
cd "$(dirname "$0")"
tools=/opt/ha-hub/android
framework=$(dpkg -L android-framework-res | grep -m1 'framework-res.apk$')
rm -rf build && mkdir -p build/stubs build/classes build/dex
javac --release 8 -nowarn -Xlint:-options -d build/stubs $(find stubs -name '*.java')
javac --release 8 -nowarn -Xlint:-options -cp build/stubs -d build/classes $(find src -name '*.java')
java -cp "$tools/r8.jar" com.android.tools.r8.D8 --release --min-api 26 --lib build/stubs \
  --output build/dex $(find build/classes -name '*.class')
aapt package -f -M AndroidManifest.xml -I "$framework" -F build/unaligned.apk
(cd build/dex && aapt add ../unaligned.apk classes.dex >/dev/null)
zipalign -f -p 4 build/unaligned.apk build/aligned.apk
apksigner sign --ks "$tools/keeper.jks" --ks-pass "file:$tools/keystore-pass" --out build/soundcheck.apk build/aligned.apk
apksigner verify build/soundcheck.apk
echo "built soundcheck.apk, $(stat -c %s build/soundcheck.apk) bytes"
