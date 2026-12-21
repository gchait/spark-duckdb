#!/bin/bash
# Default profile at every scale factor, then the tuned profile at the two
# larger-than-RAM ones.
cd "$(dirname "${0}")/.." || exit 1
set -e
s="python3 scripts/sweep.py results/sweep.jsonl --engines duckdb,polars,dask,spark \
  --queries 1,3,9,18,21"
${s} --sfs 10,30 --repeats 3 --timeout 1800
# Dask varies by up to 2.2x between runs on a quiet machine, so it gets five runs where
# the others get three.
${s} --engines dask --sfs 10,30 --repeats 5 --timeout 1800
${s} --sfs 100 --repeats 1 --timeout 1800
${s} --sfs 300 --repeats 1 --timeout 1200
${s} --sfs 100 --repeats 1 --timeout 1800 --profile tuned
${s} --sfs 300 --repeats 1 --timeout 1200 --profile tuned
# Spark as a standalone cluster on the same 8 threads and 14 GB: what clustering costs
# when it adds no hardware.
${s} --engines spark-standalone --sfs 10,30 --repeats 3 --timeout 1800
${s} --engines spark-standalone --sfs 100 --repeats 1 --timeout 1800
# A second pass of the small scale factors into its own file, to check that results
# reproduce.
python3 scripts/sweep.py results/sweep_clean.jsonl --engines duckdb,polars,dask,spark \
  --queries 1,3,9,18,21 --sfs 10,30 --repeats 3 --timeout 1800
# Full logs of the default Dask Q9 and Q18 timeouts at scale factor 300, which the first
# pass did not keep.
python3 scripts/sweep.py results/diagnostics.jsonl --engines dask --sfs 300 --queries \
  9 --repeats 1 --timeout 1200
python3 scripts/sweep.py results/diagnostics.jsonl --engines dask --sfs 300 --queries \
  18 --repeats 1 --timeout 1200
# DuckDB and Polars finish scale factor 100 in seconds, where one run is too noisy to
# compare default with tuned.
python3 scripts/sweep.py results/sweep.jsonl --engines duckdb,polars --queries \
  1,3,9,18,21 --sfs 100 --repeats 3 --timeout 1800
python3 scripts/sweep.py results/sweep.jsonl --engines duckdb,polars --queries \
  1,3,9,18,21 --sfs 100 --repeats 3 --timeout 1800 --profile tuned
# Alternate the close comparisons (Spark tuning, Spark standalone, DuckDB tuning) so
# slow spells hit them alike.
scripts/ab.sh
# The scratch disk itself, to tell disk-bound shuffles from slow engines.
scripts/disk.sh
