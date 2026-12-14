#!/usr/bin/env bash
# Builds the sound check app (tv/soundcheck) on the Hub and brings it back to
# tv/soundcheck/build/soundcheck.apk, which isn't kept in the repo. Then
# `python tools/tv.py install-soundcheck` puts it on the TV. Needs host/79-android.sh on the Hub first.
set -euo pipefail
cd "$(dirname "$0")/.."
target=${HUB:-$(python tools/house.py get hub.ssh hub@ha-hub.local)}
tar -c --exclude=soundcheck/build -C tv soundcheck | ssh "$target" 'rm -rf ~/tv-soundcheck && mkdir -p ~/tv-soundcheck && tar -x -C ~/tv-soundcheck && bash ~/tv-soundcheck/soundcheck/build.sh'
mkdir -p tv/soundcheck/build
scp -q "$target:tv-soundcheck/soundcheck/build/soundcheck.apk" tv/soundcheck/build/soundcheck.apk
echo "tv/soundcheck/build/soundcheck.apk"
