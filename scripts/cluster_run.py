"""Run TPC-H-derived queries on a Spark standalone or Dask cluster spread over several
servers and append one JSON line per run to a results file. For every query it starts
fresh daemons over the private network (the master or scheduler and one worker on the
first server, one worker on each other server), runs bench/run.py as the driver on the
first server, then removes the daemons and every server's scratch directory. Each server
holds /root/sd as copied from this repository, with a byte-identical copy of the data.

usage: cluster_run.py OUT.jsonl --engine spark-cluster|dask-cluster --sfs 100 --queries
1,3 --nodes PUB=PRIV,... [--cores 2] [--worker-mem 6g] [--executor-mem 4g] [--dask-mem
5.5GB] [--driver-mem 768m] [--timeout 1800] [--repeats 3]
"""

import argparse
import json
import os
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# run from this repository by default; on the first server, CLUSTER_KEY and
# CLUSTER_KNOWN_HOSTS point at its own key
KEY = os.environ.get("CLUSTER_KEY", str(ROOT / "keys" / "id_ed25519"))
KNOWN_HOSTS = os.environ.get("CLUSTER_KNOWN_HOSTS", str(ROOT / "keys" / "known_hosts"))
SPARK_CLASS = "/usr/local/lib/python3.13/site-packages/pyspark/bin/spark-class"
MOUNTS = (
    "-v /root/sd/data:/data:ro -v /root/sd/data/spill:/spill -v"
    " /root/sd/bench:/bench:ro -v"
    " /root/sd/data/polars-benchmark:/queries/polars-benchmark:ro -v"
    " /root/sd/data/coiled-benchmarks:/queries/coiled-benchmarks:ro"
)


def ssh(host, command, timeout=120):
    return subprocess.run(
        [
            "ssh",
            "-i",
            KEY,
            "-o",
            f"UserKnownHostsFile={KNOWN_HOSTS}",
            "-o",
            "StrictHostKeyChecking=accept-new",
            f"root@{host}",
            command,
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def reset(nodes):
    for pub, _ in nodes:
        ssh(
            pub,
            "docker rm -f sd-master sd-worker sd-driver >/dev/null 2>&1; rm -rf"
            " /root/sd/data/spill; mkdir -p /root/sd/data/spill",
        )


def start(args, nodes):
    head, head_priv = nodes[0]
    if args.engine == "spark-cluster":
        ssh(
            head,
            "docker run -d --name sd-master --network host -e SPARK_DAEMON_MEMORY=512m"
            f" sdbench {SPARK_CLASS} org.apache.spark.deploy.master.Master --host"
            f" {head_priv}",
        )
        for pub, priv in nodes:
            ssh(
                pub,
                "docker run -d --name sd-worker --network host --memory"
                f" {args.worker_mem} {MOUNTS} -e SPARK_LOCAL_DIRS=/spill -e"
                " SPARK_WORKER_DIR=/tmp/work -e SPARK_DAEMON_MEMORY=512m sdbench"
                f" {SPARK_CLASS} org.apache.spark.deploy.worker.Worker"
                f" spark://{head_priv}:7077 --host {priv} --cores {args.cores} --memory"
                f" {args.worker_mem}",
            )
        probe = (
            f'docker exec sd-master python -c "import json, urllib.request; '
            f"print(json.load(urllib.request.urlopen('http://{head_priv}:8080/json/'))"
            f"['aliveworkers'])\""
        )
    else:
        ssh(
            head,
            "docker run -d --name sd-master --network host sdbench dask scheduler"
            f" --host {head_priv}",
        )
        for pub, priv in nodes:
            ssh(
                pub,
                "docker run -d --name sd-worker --network host --memory"
                f" {args.worker_mem} {MOUNTS} sdbench dask worker"
                f" tcp://{head_priv}:8786 --host {priv} --nworkers 1 --nthreads"
                f" {args.cores} --memory-limit {args.dask_mem} --local-directory"
                " /spill",
            )
        probe = (
            f'docker exec sd-master python -c "from distributed import Client; '
            f"print(len(Client('tcp://{head_priv}:8786',"
            " timeout=10).scheduler_info()['workers']))\""
        )
    for _ in range(120):
        out = ssh(head, probe).stdout.strip()
        if out.isdigit() and int(out) == len(nodes):
            return
        time.sleep(2)
    raise RuntimeError(f"cluster did not reach {len(nodes)} workers")


def run_one(args, nodes, sf, query):
    head, head_priv = nodes[0]
    reset(nodes)
    start(args, nodes)
    env = (
        f"-e HOME=/tmp -e SPARK_MASTER=spark://{head_priv}:7077 -e"
        f" DRIVER_HOST={head_priv} -e SPARK_DRIVER_MEMORY={args.driver_mem} -e"
        f" SPARK_EXECUTOR_MEMORY={args.executor_mem} -e"
        f" SPARK_EXECUTOR_CORES={args.cores} -e DASK_SCHEDULER=tcp://{head_priv}:8786"
    )
    cmd = (
        f"docker run --name sd-driver --network host {env} {MOUNTS} -w /tmp sdbench "
        f"python /bench/run.py {args.engine} {sf} {query}"
    )
    started = time.strftime("%Y-%m-%dT%H:%M:%S")
    t0 = time.monotonic()
    try:
        proc = ssh(head, cmd, timeout=args.timeout)
        out, err, timed_out = proc.stdout, proc.stderr, False
    except subprocess.TimeoutExpired as e:
        out, err, timed_out = (
            (e.stdout or b"").decode(),
            (e.stderr or b"").decode(),
            True,
        )
    wall = round(time.monotonic() - t0, 2)
    line = next((l for l in out.splitlines() if l.startswith("RESULT ")), None)
    result = (
        json.loads(line[7:])
        if line
        else {
            "engine": args.engine,
            "sf": str(sf),
            "query": query,
            "profile": "default",
        }
    )
    result.update(wall_s=wall, started=started, nodes=len(nodes))
    if timed_out:
        result["status"] = "timeout"
    elif not line:
        result["status"] = "exit_no_result"
    if result["status"] != "ok":
        result["stderr_tail"] = err[-1500:]
    # the driver container's memory and scratch figures describe the first server only,
    # so they are dropped
    result.pop("peak_anon_gb", None)
    result.pop("peak_spill_gb", None)
    reset(nodes)
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("out")
    p.add_argument("--engine", choices=["spark-cluster", "dask-cluster"], required=True)
    p.add_argument("--sfs", required=True)
    p.add_argument("--queries", required=True)
    p.add_argument(
        "--nodes",
        required=True,
        help="comma-separated PUBLIC=PRIVATE addresses, the first is the head",
    )
    p.add_argument("--cores", default="2")
    p.add_argument("--worker-mem", default="6g")
    p.add_argument("--executor-mem", default="4g")
    p.add_argument("--dask-mem", default="5.5GB")
    p.add_argument("--driver-mem", default="768m")
    p.add_argument("--timeout", type=int, default=1800)
    p.add_argument("--repeats", type=int, default=1)
    args = p.parse_args()
    nodes = [tuple(n.split("=")) for n in args.nodes.split(",")]
    done = {}
    if Path(args.out).exists():
        with open(args.out) as existing:
            for r in map(json.loads, existing):
                key = (r["engine"], str(r["sf"]), r["query"])
                ok, failed = done.get(key, (0, False))
                done[key] = (ok + (r["status"] == "ok"), failed or r["status"] != "ok")
    with open(args.out, "a") as f:
        # one pass over every query per repeat, so a slow stretch of time spreads over
        # all of them
        for _ in range(args.repeats):
            for sf in args.sfs.split(","):
                for query in map(int, args.queries.split(",")):
                    ok, failed = done.get((args.engine, sf, query), (0, False))
                    if failed or ok >= args.repeats:
                        continue
                    r = run_one(args, nodes, sf, query)
                    done[args.engine, sf, query] = (
                        ok + (r["status"] == "ok"),
                        r["status"] != "ok",
                    )
                    f.write(json.dumps(r) + "\n")
                    f.flush()
                    print(
                        r["engine"],
                        r["sf"],
                        r["query"],
                        r["status"],
                        r.get("query_s"),
                        r["wall_s"],
                        flush=True,
                    )


if __name__ == "__main__":
    main()
