#!/bin/bash
# Compare close variants of one engine by alternating them run by run, so a slow spell
# on the machine hits every variant alike: three rounds, each running every variant
# once, into results/ab.jsonl.
cd "$(dirname "${0}")/.." || exit 1
set -e
for round in 1 2 3; do
  for variant in "spark default" "spark tuned" "spark-standalone default" \
    "duckdb default" "duckdb tuned"; do
    read -r engine profile <<< "${variant}"
    queries=$([ "${engine}" = duckdb ] && echo 1,9,18 || echo 3,9)
    python3 scripts/sweep.py results/ab.jsonl --engines "${engine}" --profile \
      "${profile}" --sfs 100 \
      --queries "${queries}" --repeats "${round}" --timeout 1800
  done
done
