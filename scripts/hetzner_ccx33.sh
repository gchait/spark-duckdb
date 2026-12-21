#!/bin/bash
# The single-server side of the comparison with four CCX13s, on one CCX33, three runs of
# each query: every engine with the whole server, then Spark and Dask with exactly the
# memory the four CCX13s give their workers (16 GB of Spark executor heap, four Dask
# workers of 5.5 GB). Expects data/sf100-relaxed.
cd "$(dirname "${0}")/.." || exit 1
set -e
bash scripts/host_info.sh > results/hetzner_ccx33_host.txt
q=(--queries "1,3,9,18,21" --repeats 3 --sfs 100 --timeout 1800)
python3 scripts/sweep.py results/hetzner_ccx33_whole.jsonl --engines \
  duckdb,polars,dask,spark "${q[@]}" --mem 28g \
  --spark-driver-memory 20g
python3 scripts/sweep.py results/hetzner_ccx33_matched.jsonl --engines dask,spark \
  "${q[@]}" --mem 24g \
  --spark-driver-memory 16g --dask-memory-limit 5.5GB
echo QUEUE-DONE
