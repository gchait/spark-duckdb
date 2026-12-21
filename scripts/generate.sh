#!/bin/bash
# Generate each given TPC-H scale factor with tpchgen-cli and convert it to the copy
# every engine reads, keeping only the converted copy. VENV names a virtualenv holding
# tpchgen-cli, duckdb and pyarrow (default .venv).
set -e
cd "$(dirname "${0}")/.."
VENV=${VENV:-.venv}
for sf in "${@}"; do
  "${VENV}/bin/tpchgen-cli" parquet -s "${sf}" --parts $((sf * 2)) -o "data/sf${sf}" \
    > /dev/null
  "${VENV}/bin/python" scripts/relax.py "${sf}" --delete-source
  rm -rf "data/sf${sf}"
done
