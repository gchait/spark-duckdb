#!/bin/bash
# The local benchmark's limits (8 threads, 14 GB) on the same CCX33, whose disk has no
# write cliff: three runs of each query from scale factor 10 to 100, then one at 300,
# which needs most of the disk for itself and its scratch.
cd "$(dirname "${0}")/.." || exit 1
set -e
q=(--engines "duckdb,polars,dask,spark" --queries "1,3,9,18,21" --timeout 1800)
VENV=/root/venv bash scripts/generate.sh 10 30
python3 scripts/sweep.py results/hetzner_ccx33_limits.jsonl "${q[@]}" --sfs 10,30,100 \
  --repeats 3
rm -rf data/sf10-relaxed data/sf30-relaxed data/sf100-relaxed
VENV=/root/venv bash scripts/generate.sh 300
python3 scripts/sweep.py results/hetzner_ccx33_limits.jsonl "${q[@]}" --sfs 300 \
  --repeats 1
echo SIZES-DONE
