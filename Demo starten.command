#!/bin/bash
set -eu
cd -P -- "$(dirname -- "$0")"
./hf demo --interaktiv || { printf '\nDie Demo wurde angehalten.\n'; exit 1; }
printf '\nZum Schließen die Eingabetaste drücken.\n'
read -r || :
