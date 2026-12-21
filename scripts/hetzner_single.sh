#!/bin/bash
# The local benchmark's exact limits on a Hetzner CCX33 (8 dedicated vCPU, 32 GB, local
# NVMe), a disk without a write cliff, at scale factors 100 and 300. Expects data/sf1,
# data/sf1-relaxed and data/sf100-relaxed; generates sf300 itself.
cd "$(dirname "${0}")/.." || exit 1
set -e
q=(--engines "duckdb,polars,dask,spark" --queries "1,3,9,18,21" --repeats 1)
for n in 1 3 9 18 21; do
  docker run --rm -e HOME=/tmp -e SPARK_DRIVER_MEMORY=4g --cpuset-cpus 0-7 --memory \
    14g -v "${PWD}/data:/data:ro" \
    -v "${PWD}/bench:/bench:ro" \
    -v "${PWD}/data/polars-benchmark:/queries/polars-benchmark:ro" \
    -v "${PWD}/data/coiled-benchmarks:/queries/coiled-benchmarks:ro" --tmpfs \
    /spill:exec -w /tmp sdbench \
    python /bench/check_answers.py "${n}" 2>&1 | grep -oE 'q[0-9]+ [a-z]+: .*' \
    >> results/hetzner_answers.txt
done
python3 scripts/sweep.py results/hetzner_local_limits.jsonl "${q[@]}" --sfs 100 \
  --timeout 1800
rm -rf data/sf100-relaxed
VENV=/root/venv bash scripts/generate.sh 300
python3 scripts/sweep.py results/hetzner_local_limits.jsonl "${q[@]}" --sfs 300 \
  --timeout 1200
echo QUEUE-DONE
