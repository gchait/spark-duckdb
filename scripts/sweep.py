"""Run bench/run.py in a fresh resource-limited container per (engine, scale factor,
query, repeat) and append one JSON line per run to a results file. A container the
kernel OOM-kills, or one that outlives the timeout, is recorded as such instead of a
timing, and its full log goes to data/logs/. The results file is the checkpoint: a
combination that already has its repeats, or a failure, is skipped, and SIGTERM or
Ctrl-C removes the running container and exits without recording that run.

usage: sweep.py OUT.jsonl --engines duckdb,polars --sfs 10,30 --queries 1,3 [--repeats
3] [--cpus 0-7] [--mem 14g] [--spark-driver-memory 10g] [--timeout 1800]
[--dask-memory-limit 5.5GB] [--profile tuned]
"""

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import cast

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SPILL = DATA / "spill"
LOGS = DATA / "logs"
# how an engine got into trouble: Dask's nanny restarting or pausing workers, retries
# giving up, the JVM running out
LOG_EVENTS = [
    "exceeded 95% memory budget",
    "Restarting worker",
    "Worker is at",
    "paused",
    "KilledWorker",
    "CommClosedError",
    "OutOfMemoryError",
    "Unable to acquire",
    "No space left on device",
    "Out of Memory Error",
]


class Args(argparse.Namespace):
    out: str = ""
    engines: str = ""
    sfs: str = ""
    queries: str = ""
    repeats: int = 3
    cpus: str = "0-7"
    mem: str = "14g"
    spark_driver_memory: str = "10g"
    timeout: int = 1800
    dask_memory_limit: str | None = None
    profile: str = "default"


def run_one(args: Args, engine: str, sf: str, query: int) -> dict[str, object]:
    name = f"sdbench-{engine}-{sf}-{query}-{args.profile}"
    _ = subprocess.run(["docker", "rm", "-f", name], check=False, capture_output=True)
    shutil.rmtree(SPILL, ignore_errors=True)
    SPILL.mkdir()
    cmd = [
        "docker",
        "run",
        "--name",
        name,
        "--user",
        f"{os.getuid()}:{os.getgid()}",
        "-e",
        "HOME=/tmp",
        "--cpuset-cpus",
        args.cpus,
        "--memory",
        args.mem,
        "--memory-swap",
        args.mem,
        "-e",
        f"SPARK_DRIVER_MEMORY={args.spark_driver_memory}",
        "-e",
        f"PROFILE={args.profile}",
        *(
            ["-e", f"DASK_MEMORY_LIMIT={args.dask_memory_limit}"]
            if args.dask_memory_limit
            else []
        ),
        "-v",
        f"{DATA}:/data:ro",
        "-v",
        f"{SPILL}:/spill",
        "-v",
        f"{ROOT / 'bench'}:/bench:ro",
        "-v",
        f"{DATA / 'polars-benchmark'}:/queries/polars-benchmark:ro",
        "-v",
        f"{DATA / 'coiled-benchmarks'}:/queries/coiled-benchmarks:ro",
        "-w",
        "/tmp",
        "sdbench",
        "python",
        "/bench/run.py",
        engine,
        str(sf),
        str(query),
    ]
    started = time.strftime("%Y-%m-%dT%H:%M:%S")
    load = os.getloadavg()[0]
    start = time.monotonic()
    try:
        proc = subprocess.run(
            cmd, check=False, capture_output=True, text=True, timeout=args.timeout
        )
        out, err = proc.stdout, proc.stderr
        timed_out = False
    except subprocess.TimeoutExpired as e:
        _ = subprocess.run(["docker", "kill", name], check=False, capture_output=True)
        out, err = (e.stdout or b"").decode(), (e.stderr or b"").decode()
        timed_out = True
    except KeyboardInterrupt:
        # the container can still be starting when the signal lands, so keep removing it
        # for a few seconds
        for _ in range(10):
            time.sleep(1)
            _ = subprocess.run(
                ["docker", "rm", "-f", name], check=False, capture_output=True
            )
        shutil.rmtree(SPILL, ignore_errors=True)
        raise
    wall = round(time.monotonic() - start, 2)
    inspect = subprocess.run(
        ["docker", "inspect", "--format", "{{json .State}}", name],
        check=False,
        capture_output=True,
        text=True,
    )
    if inspect.returncode != 0:
        raise RuntimeError(f"container {name} never ran: {err[-500:]}")
    state = cast(dict[str, object], json.loads(inspect.stdout))
    _ = subprocess.run(["docker", "rm", "-f", name], check=False, capture_output=True)
    line = next((l for l in out.splitlines() if l.startswith("RESULT ")), None)
    result: dict[str, object] = (
        cast(dict[str, object], json.loads(line[7:]))
        if line
        else {"engine": engine, "sf": str(sf), "query": query, "profile": args.profile}
    )
    result["wall_s"] = wall
    result["started"] = started
    result["host_load_before"] = round(load, 2)
    if timed_out:
        result["status"] = "timeout"
    elif state.get("OOMKilled"):
        result["status"] = "oom_killed"
    elif not line:
        result["status"] = f"exit_{state.get('ExitCode')}"
    if result["status"] != "ok":
        result["stderr_tail"] = err[-1500:]
        LOGS.mkdir(exist_ok=True)
        _ = (LOGS / f"{name}-{started}.log").write_text(err)
        result["log_events"] = {k: err.count(k) for k in LOG_EVENTS if k in err}
    shutil.rmtree(SPILL, ignore_errors=True)
    return result


def main() -> None:
    p = argparse.ArgumentParser()
    _ = p.add_argument("out")
    _ = p.add_argument("--engines", required=True)
    _ = p.add_argument("--sfs", required=True)
    _ = p.add_argument("--queries", required=True)
    _ = p.add_argument("--repeats", type=int)
    _ = p.add_argument("--cpus")
    _ = p.add_argument("--mem")
    _ = p.add_argument("--spark-driver-memory")
    _ = p.add_argument("--timeout", type=int)
    _ = p.add_argument(
        "--dask-memory-limit", help="each Dask worker's memory limit, such as 5.5GB"
    )
    _ = p.add_argument("--profile", choices=["default", "tuned"])
    args = p.parse_args(namespace=Args())
    _ = signal.signal(signal.SIGTERM, signal.default_int_handler)
    done: dict[tuple[object, str, object, object], tuple[int, bool]] = {}
    if Path(args.out).exists():
        with open(args.out) as existing:
            for line in existing:
                r = cast(dict[str, object], json.loads(line))
                key = (
                    r["engine"],
                    str(r["sf"]),
                    r["query"],
                    r.get("profile", "default"),
                )
                ok, failed = done.get(key, (0, False))
                done[key] = (ok + (r["status"] == "ok"), failed or r["status"] != "ok")
    with open(args.out, "a") as f:
        for sf in args.sfs.split(","):
            for query in map(int, args.queries.split(",")):
                for engine in args.engines.split(","):
                    ok, failed = done.get((engine, sf, query, args.profile), (0, False))
                    for _ in range(0 if failed else max(0, args.repeats - ok)):
                        r = run_one(args, engine, sf, query)
                        _ = f.write(json.dumps(r) + "\n")
                        f.flush()
                        print(
                            r["engine"],
                            r["sf"],
                            r["query"],
                            r["status"],
                            r.get("query_s"),
                            r["wall_s"],
                            r.get("peak_anon_gb"),
                            r.get("peak_spill_gb"),
                            flush=True,
                        )
                        if r["status"] != "ok":
                            break


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
