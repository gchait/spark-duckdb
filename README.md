# Spark or DuckDB for medium-sized data?

The benchmark, raw results and research notes behind
[the post](https://guyc.at/blog/spark-or-duckdb/), which has the findings and how the
test ran.

## Results

Every `results/*.jsonl` line is one run of one query: the query time without engine
startup, the total wall time, the container's peak anonymous memory (page cache
excluded) and the scratch directory's peak size. Spark's and Dask's scratch includes
their normal shuffle files, so it is more than memory-pressure spill.

| Run                                                                       | File in `results/`                                       |
| ------------------------------------------------------------------------- | -------------------------------------------------------- |
| Every engine at the local limits, scale factors 10 to 300, one CCX33      | `hetzner_ccx33_limits.jsonl`                             |
| The same limits at 100 and 300 on the first CCX33                         | `hetzner_local_limits.jsonl`                             |
| One CCX33 with the whole server, and with the cluster's worker memory     | `hetzner_ccx33_whole.jsonl`, `..._matched.jsonl`         |
| Spark and Dask on four CCX13s                                             | `hetzner_4x_ccx13.jsonl`                                 |
| Each engine's answers against DuckDB on exact-decimal data                | `hetzner_answers.txt`                                    |
| Server hardware, disk speed and write-cliff checks                        | `hetzner_*_host.txt`, `*_disk.txt`, `*_cliff_bw.log`     |
| Data size per scale factor, on disk and uncompressed                      | `sizes.txt`                                              |
| Desktop sweep, alternating A/B variants, disk, and failed-run diagnostics | `sweep*.jsonl`, `ab.jsonl`, `disk*`, `diagnostics.jsonl` |
| A Polars Q21 run at scale factor 300 with its spill statistics            | `polars_q21_sf300_ooc.txt`                               |

The desktop's times drifted with its drive's state over a day, so its variants that
differ by tens of percent (Spark tuning, Spark standalone, DuckDB tuning) are compared
only within the alternating runs in `ab.jsonl`. Its scale factors 10 and 30 are medians
of three runs, five for Dask, and 100 and 300 ran once, except DuckDB and Polars at 100,
which ran three times. Runs were capped at 30 minutes, 20 at scale factor 300.

## Layout

- `docker/Dockerfile` builds the one image every engine runs in, with pinned versions.
- `bench/run.py` runs one query on one engine inside that image and prints one result
  line. `bench/check_answers.py` compares every engine's answers against DuckDB on the
  exact-decimal data.
- `scripts/sweep.py` runs `bench/run.py` in a fresh container per run and appends to
  `results/*.jsonl`. `scripts/overnight.sh` is the queue, and
  `scripts/bench.sh start|stop|status` runs it in the background. Stopping loses only
  the query in flight, and starting again skips what the results file already has.
- `scripts/relax.py` writes the converted copy every engine reads, and
  `scripts/sizes.py` writes `results/sizes.txt`.
- `scripts/ab.sh` alternates close variants run by run into `results/ab.jsonl`, and
  `scripts/disk.sh` measures the scratch disk with fio into `results/disk.txt`. A failed
  run's full log goes to `data/logs/`, with a line every 30 seconds of CPU time, memory
  and scratch size.
- The tuned profile sets DuckDB's `preserve_insertion_order = false`, raises Polars'
  spill budget from 64 GB and grows Spark's shuffle partitions with the scale factor.
  Dask's tuned run is one worker with all 8 threads instead of four with two. Spark
  standalone runs a master and two 4-core executors inside the same container limits,
  with the same 10 GiB of heap as local mode.
- `research_notes.md` has findings from the research that the post doesn't use.
- `pyrightconfig.json` points basedpyright and VS Code's Pyright at `.venv`, which for
  that holds the packages the Dockerfile installs, `pandas-stubs==3.1.2.261202` and
  `pyarrow-stubs==26.0.1.20261224`.

## Recreating the data

`data/` is gitignored. With a venv in `.venv` holding tpchgen-cli 4.0.0, and `duckdb`
and `pyarrow` at the versions in the Dockerfile:

```sh
# exact-decimal reference for bench/check_answers.py
tpchgen-cli parquet -s 1 --parts 2 -o data/sf1
python scripts/relax.py 1

# converted copies only
scripts/generate.sh 10 30 100 300

# query sets
git clone https://github.com/pola-rs/polars-benchmark data/polars-benchmark
git -C data/polars-benchmark checkout a252141
git clone https://github.com/coiled/benchmarks data/coiled-benchmarks
git -C data/coiled-benchmarks checkout b32dbf8

docker build -t sdbench docker
```

## Hetzner runs

`keys/` is gitignored. It holds an SSH key pair (`id_ed25519`) and the `cloud-init.yaml`
each server is created with, which authorizes that key and installs Docker and Python
with venv support. `scripts/hetzner_setup.sh IP [SF ...]` sets up a server: it copies
the code, builds the image and generates data with `scripts/generate.sh`.
`scripts/host_info.sh` records each server's CPU model, memory and disk speed in
`results/`.

- The CCX33 runs `scripts/hetzner_ccx33.sh`, which gives every engine the whole server
  and Spark and Dask exactly the cluster's worker memory, then
  `scripts/hetzner_ccx33_sizes.sh`, which runs the local limits from scale factor 10
  to 300. A first CCX33 ran `scripts/hetzner_single.sh`: the answer check, the same
  limits at 100 and 300 once each, and a 60 GiB write test
  (`results/hetzner_ccx33_disk.txt`).
- The four CCX13s run `scripts/cluster_run.py`, after `scripts/cluster_prepare.sh`
  copies the first server's data to the others, checks that the copies are
  byte-identical and records each server's hardware and network throughput. Each server
  needs the same bytes because the driver plans from file footers it reads locally, and
  a copy generated separately lays out row groups differently.
- `scripts/relax.py --delete-source` removes each original file once it is converted, so
  a scale factor fits on a disk smaller than both copies together.

## TPC-H

This workload is derived from the TPC-H Benchmark and is not comparable to published
TPC-H Benchmark results, as this implementation does not comply with all requirements of
the TPC-H Benchmark.
