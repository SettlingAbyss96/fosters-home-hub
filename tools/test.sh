#!/usr/bin/env bash
# The scenario tests (tests/), on the test bench on the Hub (host/90-test-env.sh): the real packages
# in Home Assistant 2026.10.0 with a frozen clock. Extra arguments go to pytest, so
#   tools/test.sh -k wake -x
# runs just the wake-up tests and stops at the first failure. tools/ha-apps.sh runs it before every
# deploy and stops if it fails.
# A full run that passed is remembered (.tmp-bench/passed), by what was in every file that went into
# it. The clock's frozen and nothing comes off the network, so the same files can only pass again, and
# the deploy right after a test run doesn't sit through it twice. TEST_FRESH=1 runs it anyway.
# Four at a time (TEST_WORKERS), at the lowest priority and under a memory cap (TEST_MEMORY): the Hub
# is the box Home Assistant itself runs on, and a test run that ate all 8 GB once took the whole house
# down with it for 23 minutes. Over the cap only the tests die.
set -euo pipefail
cd "$(dirname "$0")/.."
files=(tests tools/setup_ha.py tools/house.py tools/build.py tools/sound_check.py tools/room_bass.py
       hub/hub_digest.py hub/digest.example.toml hub/hub_journal.py hub/hub_places.py hub/hub_why.py hub/hub_car.py
       hub/parakeet_wyoming.py hub/lva_quiet.py hub/journal.example.toml)

# which run this is. One with part of the tests (-k, a file, a marker) is never a full one
full=1
for a in "$@"; do
  case "$a" in -q|-v|-x|-W|ignore::*|--show-capture=*|--durations=*) ;; *) full=0 ;; esac
done
# the bench's own recipe is in there too, so a newer Home Assistant on it starts over
this=$(find "${files[@]}" ha/config tools/test.sh host/90-test-env.sh -type f -not -path '*/__pycache__/*' -print0 \
  | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum | cut -d' ' -f1)
if [ "$full" = 1 ] && [ "${TEST_FRESH:-0}" != 1 ] && [ "$(cat .tmp-bench/passed 2>/dev/null)" = "$this" ]; then
  echo "every test passed on exactly these files already (TEST_FRESH=1 runs them again)"
  exit 0
fi

target=${HUB:-$(python tools/house.py get hub.ssh hub@ha-hub.local)}
# the packages as tools/build.py makes them for a house with nothing filled in, which is the bench's
python tools/build.py --bench --out .tmp-bench/ha/config >/dev/null
# a run orphaned by a dropped connection would otherwise still be going
tar -c "${files[@]}" -C .tmp-bench ha/config | ssh "$target" '
  systemctl --user stop ha-tests.scope 2>/dev/null
  rm -rf ~/ha-test/work && mkdir -p ~/ha-test/work && tar -x -C ~/ha-test/work'
args=$(printf '%q ' "$@")
code=0
ssh "$target" "cd ~/ha-test/work/tests && systemd-run --user --scope --quiet --collect --unit=ha-tests \
  -p MemoryMax=${TEST_MEMORY:-2600M} -p MemorySwapMax=0 choom -n 1000 -- nice -n 19 \
  ~/ha-test/venv/bin/python -m pytest -q -p no:cacheprovider --timeout 180 -n ${TEST_WORKERS:-4} $args" || code=$?
# (killed by a signal, ssh says 255)
[ "$code" != 255 ] || echo "the run was cut off: over its memory cap (TEST_MEMORY), or the connection dropped"
[ "$code" = 0 ] || exit "$code"
[ "$full" = 0 ] || echo "$this" >.tmp-bench/passed
