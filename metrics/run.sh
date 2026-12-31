#!/bin/sh
# Mede o acoplamento de um checkout e grava metrics/results/<nome>.csv e .svg.
# Uso: ./metrics/run.sh <caminho/para/app/helpdesk> <nome>
set -eu

if [ $# -ne 2 ] || [ ! -d "$1" ]; then
  echo "uso: $0 <caminho/para/app/helpdesk> <nome>" >&2
  exit 2
fi

metrics=$(cd "$(dirname "$0")" && pwd)
source=$(cd "$1" && pwd)
package=$(basename "$source")

exec docker run --rm --user "$(id -u):$(id -g)" \
  -e PYTHONDONTWRITEBYTECODE=1 \
  -v "$metrics:/metrics" \
  -v "$source:/source/$package:ro" \
  python:3.12-slim \
  python /metrics/measure.py "/source/$package" "$2"
