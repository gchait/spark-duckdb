"""Run one TPC-H-derived query on one engine inside the benchmark container and print
one JSON result line.

The query texts come from pola-rs/polars-benchmark (DuckDB SQL, Spark SQL, Polars) and
coiled/benchmarks (Dask), mounted at /queries. While the query runs, a sampler records
the container's peak anonymous memory (cgroup memory.stat, so page cache is excluded)
and the peak size of the spill directory.

With PROFILE=tuned, each engine also gets the setting its own documentation suggests for
larger-than-memory work.

usage: run.py ENGINE SF QUERY
"""

import importlib
import json
import os
import sys
import threading
import time
import traceback
from collections.abc import Callable
from typing import cast

ENGINE, SF, QUERY = sys.argv[1], sys.argv[2], int(sys.argv[3])
TUNED = os.environ.get("PROFILE") == "tuned"
# Every engine reads the same copy, with dates as timestamp_s and decimals as double
# (scripts/relax.py): the schema Coiled's Dask queries were written for and the one
# Coiled's TPC-H comparison gave all four engines.
DATA = f"/data/sf{SF}-relaxed"
SPILL = "/spill"
TABLES = [
    "customer",
    "lineitem",
    "nation",
    "orders",
    "part",
    "partsupp",
    "region",
    "supplier",
]
CPUS = len(os.sched_getaffinity(0))
with open("/sys/fs/cgroup/memory.max") as f:
    limit = f.read().strip()
MEM = int(limit) if limit.isdigit() else None

peak = {"anon": 0, "spill": 0}
done = threading.Event()


def spill_bytes() -> int:
    total = 0
    for root, _, files in os.walk(SPILL):
        for f in files:
            try:
                total += os.lstat(os.path.join(root, f)).st_blocks * 512
            except FileNotFoundError:
                pass
    return total


def sample() -> None:
    start, last = time.monotonic(), 0.0
    anon = 0
    while not done.is_set():
        with open("/sys/fs/cgroup/memory.stat") as f:
            for line in f:
                if line.startswith("anon "):
                    anon = int(line.split()[1])
                    peak["anon"] = max(peak["anon"], anon)
                    break
        spill = spill_bytes()
        peak["spill"] = max(peak["spill"], spill)
        # a progress line every 30 s, so the log of a run that times out shows whether
        # it was still working
        if time.monotonic() - last >= 30:
            last = time.monotonic()
            with open("/sys/fs/cgroup/cpu.stat") as f:
                cpu = next(int(l.split()[1]) for l in f if l.startswith("usage_usec"))
            print(
                (
                    f"PROGRESS {last - start:.0f}s cpu={cpu / 1e6:.0f}s"
                    f" anon={anon / 2**30:.2f}GB scratch={spill / 2**30:.2f}GB"
                ),
                file=sys.stderr,
                flush=True,
            )
        _ = done.wait(0.25)


def duckdb_query() -> Callable[[], int]:
    import duckdb

    sys.path.insert(0, "/queries/polars-benchmark")
    utils = importlib.import_module("queries.duckdb.utils")
    con = duckdb.connect()
    _ = con.execute(f"SET temp_directory = '{SPILL}'")
    # DuckDB counts the host's CPUs, not the container's cpuset, so it would start more
    # threads than it has cores
    _ = con.execute(f"SET threads = {CPUS}")
    if TUNED:
        _ = con.execute("SET preserve_insertion_order = false")
    for t in TABLES:
        _ = con.execute(
            f"CREATE VIEW {t} AS SELECT * FROM read_parquet('{DATA}/{t}/*.parquet')"
        )
    captured: dict[str, str] = {}

    def scan_ds(t: str) -> str:
        return t

    def run_query(_: object, sql: str) -> str:
        return captured.setdefault("sql", sql)

    utils._scan_ds = scan_ds  # pyright: ignore[reportAttributeAccessIssue]
    utils.run_query = run_query  # pyright: ignore[reportAttributeAccessIssue]
    cast(Callable[[], None], importlib.import_module(f"queries.duckdb.q{QUERY}").q)()
    return lambda: len(con.sql(captured["sql"]).fetchall())


def polars_query() -> Callable[[], int]:
    # Polars spills to /var/tmp/polars-$USER/spill by default; put it where the sampler
    # and the other engines spill
    os.environ["POLARS_OOC_SPILL_DIR"] = SPILL
    if TUNED:
        os.environ["POLARS_OOC_DISK_BUDGET_MB"] = str(600_000)
    import polars as pl

    sys.path.insert(0, "/queries/polars-benchmark")
    mod = importlib.import_module(f"queries.polars.q{QUERY}")
    q = cast(Callable[..., pl.LazyFrame], mod.q)
    lf = q(**{t: pl.scan_parquet(f"{DATA}/{t}/*.parquet") for t in TABLES})
    return lambda: lf.collect().height


def dask_query() -> Callable[[], int]:
    from distributed import Client, LocalCluster

    sys.path.insert(0, "/queries/coiled-benchmarks/tests/tpch")
    import dask.dataframe as dd

    dask_queries = importlib.import_module("dask_queries")

    # Dask otherwise makes one partition per file, which ran its workers out of memory
    # in testing; 64 MiB blocks split each lineitem file in four.
    original = cast(Callable[..., dd.DataFrame], dd.read_parquet)

    def read_parquet(path: str, **kwargs: object) -> dd.DataFrame:
        return original(path, blocksize="64MiB", **kwargs)

    dd.read_parquet = read_parquet

    if ENGINE == "dask-cluster":
        # workers on other machines, started by scripts/cluster_run.py
        _client = Client(os.environ["DASK_SCHEDULER"])
    else:
        workers, threads = (1, CPUS) if TUNED else (CPUS // 2, 2)
        # DASK_MEMORY_LIMIT matches each worker's budget to a cluster's; the default
        # splits the container's limit evenly
        _client = Client(
            LocalCluster(
                n_workers=workers,
                threads_per_worker=threads,
                local_directory=SPILL,
                memory_limit=os.environ.get("DASK_MEMORY_LIMIT", "auto"),
            )
        )
    query = cast(
        Callable[[str, None, int], dd.DataFrame],
        getattr(dask_queries, f"query_{QUERY:02d}"),
    )
    df = query(f"{DATA}/", None, int(SF))
    return lambda: len(df.compute())  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]


def start_standalone() -> str:
    """Start a Spark standalone master and two workers of half the cores each in this
    container, so the cluster shares the same CPU and memory limits as local mode.
    Returns the master URL."""
    import http.client
    import subprocess
    import urllib.request

    import pyspark

    spark_class = os.path.join(os.path.dirname(pyspark.__file__), "bin", "spark-class")
    # the master and worker daemons default to 1 GB heaps each; they need far less, and
    # the executors need the room
    env = dict(
        os.environ,
        SPARK_LOCAL_DIRS=SPILL,
        SPARK_WORKER_DIR="/tmp/work",
        SPARK_DAEMON_MEMORY="512m",
    )
    with open("/tmp/daemons.log", "w") as log:
        _ = subprocess.Popen(
            [
                spark_class,
                "org.apache.spark.deploy.master.Master",
                "--host",
                "127.0.0.1",
            ],
            env=env,
            stdout=log,
            stderr=log,
        )
        for _ in range(2):
            _ = subprocess.Popen(
                [
                    spark_class,
                    "org.apache.spark.deploy.worker.Worker",
                    "spark://127.0.0.1:7077",
                    "--cores",
                    str(CPUS // 2),
                    "--memory",
                    "5g",
                ],
                env=env,
                stdout=log,
                stderr=log,
            )
    for _ in range(120):
        try:
            response = cast(
                http.client.HTTPResponse,
                urllib.request.urlopen("http://127.0.0.1:8080/json/"),
            )
            state = cast(dict[str, object], json.load(response))
            if state["aliveworkers"] == 2:
                return "spark://127.0.0.1:7077"
        except OSError:
            pass
        time.sleep(1)
    raise RuntimeError("standalone cluster did not start")


def spark_query() -> Callable[[], int]:
    from pyspark.sql import DataFrame, SparkSession

    sys.path.insert(0, "/queries/polars-benchmark")
    utils = importlib.import_module("queries.pyspark.utils")
    if ENGINE == "spark-standalone":
        # same 10 GB of heap as local mode: 2 GB for the driver, 4 GB for each of two
        # executors
        spark = (
            SparkSession.builder.master(start_standalone())
            .config("spark.driver.memory", "2g")
            .config("spark.executor.memory", "4g")
            .config("spark.executor.cores", str(CPUS // 2))
        )
    elif ENGINE == "spark-cluster":
        # executors on other machines, started by scripts/cluster_run.py; the driver
        # only plans and collects
        spark = (
            SparkSession.builder.master(os.environ["SPARK_MASTER"])
            .config("spark.driver.host", os.environ["DRIVER_HOST"])
            .config("spark.driver.memory", os.environ["SPARK_DRIVER_MEMORY"])
            .config("spark.executor.memory", os.environ["SPARK_EXECUTOR_MEMORY"])
            .config("spark.executor.cores", os.environ["SPARK_EXECUTOR_CORES"])
        )
    else:
        spark = SparkSession.builder.master(f"local[{CPUS}]").config(
            "spark.driver.memory", os.environ["SPARK_DRIVER_MEMORY"]
        )
    spark = (
        spark.config("spark.local.dir", SPILL)
        .config("spark.log.level", "ERROR")
        .config("spark.ui.enabled", "false")
    )
    if TUNED:
        # more shuffle partitions as data grows, so each sorts and spills in smaller
        # pieces; AQE coalesces small ones
        spark = spark.config("spark.sql.shuffle.partitions", str(max(200, 8 * int(SF))))
    spark = spark.getOrCreate()

    def read(t: str) -> DataFrame:
        df = spark.read.parquet(f"{DATA}/{t}")
        df.createOrReplaceTempView(t)
        return df

    captured: dict[str, DataFrame] = {}

    def run_query(_: object, df: DataFrame) -> DataFrame:
        return captured.setdefault("df", df)

    utils._read_ds = read  # pyright: ignore[reportAttributeAccessIssue]
    utils.run_query = run_query  # pyright: ignore[reportAttributeAccessIssue]
    cast(Callable[[], None], importlib.import_module(f"queries.pyspark.q{QUERY}").q)()
    return lambda: len(captured["df"].collect())


def main() -> None:
    result: dict[str, object] = {
        "engine": ENGINE,
        "sf": SF,
        "query": QUERY,
        "profile": "tuned" if TUNED else "default",
        "cpus": CPUS,
        "mem_limit": MEM,
    }
    threading.Thread(target=sample, daemon=True).start()
    t0 = time.monotonic()
    try:
        execute = {
            "duckdb": duckdb_query,
            "polars": polars_query,
            "dask": dask_query,
            "spark": spark_query,
            "spark-standalone": spark_query,
            "spark-cluster": spark_query,
            "dask-cluster": dask_query,
        }[ENGINE]()
        result["setup_s"] = round(time.monotonic() - t0, 2)
        t1 = time.monotonic()
        result["rows"] = execute()
        result["query_s"] = round(time.monotonic() - t1, 2)
        result["status"] = "ok"
    except BaseException as e:  # noqa: BLE001 - every failure is a result to record
        result["status"] = "error"
        result["error"] = f"{type(e).__name__}: {e}"[:500]
        traceback.print_exc(file=sys.stderr)
    done.set()
    result["peak_anon_gb"] = round(peak["anon"] / 2**30, 2)
    result["peak_spill_gb"] = round(peak["spill"] / 2**30, 2)
    print("RESULT " + json.dumps(result), flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
