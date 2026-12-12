#!/bin/bash
set -eu
cd -P -- "$(dirname -- "$0")"
status=0
./hf einrichten || status=$?
if [[ -t 0 ]]; then
  printf '\nZum Schließen die Eingabetaste drücken.\n'
  read -r || :
fi
exit "$status"
