#!/bin/bash
# Runs Gradle and keeps its output in a file: bash gradle.sh <log file> <what Gradle should do ...>
# When the package server refuses a download, it waits and tries again, at most three times. A failed test or build is never repeated.
log=$1; shift
cd "$(dirname "${BASH_SOURCE[0]}")/../../../android" || exit 1
for attempt in 1 2 3; do
  ./gradlew --console=plain "$@" 2>&1 | tee "$log"
  code=${PIPESTATUS[0]}
  if [ "$code" = 0 ] || grep -q "There were failing tests" "$log" || ! grep -qE "Could not (GET|HEAD|download) |Received status code (429|5[0-9][0-9]) " "$log"; then exit "$code"; fi
  echo "A download was refused. Next attempt in $((attempt * 30)) seconds."
  sleep $((attempt * 30))
done
exit "$code"
