#!/bin/bash
set -eu
cd "$(dirname "$0")"
for py in /opt/homebrew/bin/python3 /usr/local/bin/python3 python3; do
  if "$py" -B -c 'import sys; sys.exit(sys.version_info < (3,10))' 2>/dev/null; then
    "$py" -B factory.py demo --interaktiv || { printf '\nDie Demo wurde angehalten.\n'; exit 1; }
    printf '\nZum Schließen die Eingabetaste drücken.\n'
    read -r || :
    exit 0
  fi
done
printf 'Python ab Version 3.10 wird benötigt.\n' >&2
exit 1
