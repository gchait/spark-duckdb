# Spark or DuckDB for medium-sized data?

DuckDB or Polars, on one machine. On 8 CPU threads and 14 GiB of memory they ran five TPC-H-derived queries 11 to 19
times faster than Spark and Dask from 3.5 to 36 GB of Parquet, and still 7 to 11 times faster at 109 GB. Splitting the
same cores and memory across four servers made Spark 17% slower and Dask 18% faster, still ten times behind DuckDB on
one. The write-up is the post [Spark or DuckDB for medium-sized data?](https://guyc.at/blog/spark-or-duckdb/); this
repository holds the benchmark, its raw results and the sourced research behind it.

## Results

The Hetzner runs are the reference; the desktop runs carry the caveats at the end.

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

## Layout

- `research_notes/` holds sourced findings, one file per topic, and `reports/` the synthesis written before the
  benchmark. Every fact there carries the URL it came from and a quote.
- `docker/Dockerfile` builds the one image every engine runs in, with pinned versions.
- `bench/run.py` runs one query on one engine inside that image and prints one result line; `bench/check_answers.py`
  compares every engine's answers against DuckDB on the exact-decimal data.
- `scripts/sweep.py` runs `bench/run.py` once per container and appends to `results/*.jsonl`; `scripts/overnight.sh` is
  the queue, and `scripts/bench.sh start|stop|status` runs it in the background. Stopping loses only the query in
  flight; starting again skips what the results file already has.
- `scripts/relax.py` writes the converted copy every engine reads, and `scripts/sizes.py` writes `results/sizes.txt`.
- `scripts/ab.sh` alternates close variants run by run into `results/ab.jsonl`, and `scripts/disk.sh` measures the
  scratch disk with fio into `results/disk.txt`. A failed run's full log, with a progress line every 30 seconds (CPU
  time, memory, scratch size), goes to `data/logs/`.

## Recreating the data

`data/` is gitignored. With a venv in `.venv` holding tpchgen-cli 4.0.0, and `duckdb` and `pyarrow` at the versions in
the Dockerfile:

```sh
tpchgen-cli parquet -s 1 --parts 2 -o data/sf1      # exact-decimal reference for bench/check_answers.py
python scripts/relax.py 1
scripts/generate.sh 10 30 100 300                    # converted copies only
git clone https://github.com/pola-rs/polars-benchmark data/polars-benchmark    # a252141
git clone https://github.com/coiled/benchmarks data/coiled-benchmarks          # b32dbf8
docker build -t sdbench docker
```

## Method

Each run is a fresh container limited to 8 CPU threads (`--cpuset-cpus 0-7`, four cores with their hyperthreads) and 14
GiB of memory with no swap. That is 1.75 GiB per thread, near cloud compute-optimized machines and below general-purpose
ones (4 GB per vCPU), which weighs more on the JVM and Dask than on DuckDB and Polars.

- **Queries:** Q1 (scan and aggregate), Q3 (join), Q9 (six-table join), Q18 (large group-by) and Q21 (lineitem joined to
  itself), from polars-benchmark for DuckDB, Polars and Spark SQL and from Coiled's benchmarks for Dask.
- **Data:** every engine reads the same copy, with dates as `timestamp_s` and decimals as `double`: the schema Coiled's
  Dask queries need and the one Coiled's comparison gave all four engines. At scale factor 1, all five queries on all
  four engines match DuckDB's answers on the exact-decimal data.
- **Defaults, plus what is needed to run:** DuckDB's threads are set to the container's CPUs (it reads a CPU quota but
  not a CPU set), Spark's driver memory to 10 GiB (it ignores the container limit and defaults to 1 GiB), Dask reads in
  64 MiB blocks (one partition per file ran its workers out of memory), and every engine's scratch directory is
  `/spill`.
- **Tuned profile:** DuckDB `preserve_insertion_order = false`; Polars' spill disk budget raised from 64 GB; Spark
  shuffle partitions grown with the scale factor. Dask's tuned run is an alternative layout, one worker with all 8
  threads instead of four with two, so a single worker gets the whole memory budget.
- **Spark standalone:** a master and two 4-core executors inside the same container limits, with the same 10 GiB of heap
  as local mode, to measure what clustering costs when it adds no hardware.
- **Measured:** query time (startup excluded; total wall time recorded too), peak anonymous memory of the container
  (page cache excluded) and peak size of the scratch directory. Scratch use includes Spark's and Dask's normal shuffle
  files, so it is not only memory-pressure spill.

## Hetzner runs

`keys/` is gitignored. It holds an SSH key pair (`id_ed25519`), and the `cloud-init.yaml` each server is created with,
which authorizes that key and installs Docker and Python with venv support. Servers are set up with
`scripts/hetzner_setup.sh IP [SF ...]`, which copies the code, builds the image and generates data with
`scripts/generate.sh`. `scripts/host_info.sh` records each server's CPU model, memory and disk speed in `results/`.

- **One CCX33** (8 dedicated vCPUs, 32 GB, local NVMe) runs `scripts/hetzner_ccx33.sh`, every engine with the whole
  server and Spark and Dask with exactly the cluster's worker memory, then `scripts/hetzner_ccx33_sizes.sh`, the local
  limits from scale factor 10 to 300 on a disk without a write cliff. A first CCX33 ran `scripts/hetzner_single.sh`: the
  answer check, the same limits at 100 and 300 once each, and a 60 GiB write with no cliff
  (`results/hetzner_ccx33_disk.txt`).
- **Four CCX13s** (2 dedicated vCPUs, 8 GB each, the same total cores and memory) on one private network run
  `scripts/cluster_run.py`, after `scripts/cluster_prepare.sh` copies the first server's data to the others, checks the
  copies are byte-identical and records each server's hardware and network throughput. The driver plans from file
  footers it reads locally, and a copy generated separately lays out row groups differently. The first server also runs
  the Spark master or Dask scheduler and the driver.
- `scripts/relax.py --delete-source` removes each original file once it is converted, so a scale factor fits on a disk
  smaller than both copies together.

## Caveats

The Hetzner results are the reference: one server with a recorded CPU and a disk without a write cliff, three runs of
each query up to scale factor 100, within 12% of each other. The desktop results (`results/sweep*.jsonl`,
`results/ab.jsonl`) carry the caveats below.

- The desktop's scratch disk is a consumer NVMe drive Corsair lists as 3D QLC. Writing 60 GiB, it ran at 1.1 to 2.0
  GiB/s for the first 4.8 GiB and at 16 to 149 MiB/s after that, 86 MiB/s on average (`results/disk_cliff_bw.log`).
  Spark and Dask shuffle tens of GB through it at that rate; DuckDB and Polars barely spill, so it weighs far more on
  the first two.
- Absolute times drift with the drive's state over a day, so comparisons are between runs close together in time.
  Variants that differ by tens of percent (Spark tuning, Spark standalone, DuckDB tuning) are compared only from the
  alternating runs in `results/ab.jsonl`; the sequential tuned pass ran hours after the default one.
- Scale factors 10 and 30 report the median of three runs, five for Dask, whose times vary more between runs; 100 and
  300 run once, with a 30- and 20-minute cap.
- This workload is derived from the TPC-H Benchmark and is not comparable to published TPC-H Benchmark results, as this
  implementation does not comply with all requirements of the TPC-H Benchmark.
