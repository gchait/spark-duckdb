# One big machine outruns the cluster, mostly

For data between tens of gigabytes and a few terabytes, a single rented machine is almost never too small on capacity.
**DuckDB finished all 22 TPC-H queries at scale factor 100,000 (about 100 TB of CSV-equivalent data) on one AWS
i8g.48xlarge with 1.5 TB of RAM**, spilling about 7 TB to local NVMe
([DuckDB](https://duckdb.org/2025/10/09/benchmark-results-14-lts.html)), and an ordinary account can rent 3 to 6 TiB of
RAM and 384 vCPUs on demand for roughly $24 to $49 an hour on any of the three big clouds. One machine stops being
enough for other reasons: an engine that fails ungracefully once data passes RAM, a spill disk that fills, object-store
bandwidth that one network card can't match, or a two-socket NUMA layout that hurts single-node engines. The four
engines differ most in how they fail. As of their December 2026 releases, DuckDB 2.0, Polars 2.2 and Dask 2026.11 all
read the container's memory limit and spill by default, while Spark sizes its heap from a 1 GB default and depends
entirely on configuration. Scaling out at equal spend buys aggregate disk and network bandwidth, which wins scan-heavy
queries. It loses join-heavy queries to the shuffle. The only equal-price test across these sizes found the two roughly
tied overall, and it covered Polars alone. No published study sweeps data size as a multiple of RAM across all four
engines, and none pits Spark or Dask on several small nodes against DuckDB or Polars on one big node at equal cost. A
Hetzner CCX test that fills both gaps costs a few euros per run.

## Only four of a dozen comparisons run Spark on a real cluster

About a dozen relevant comparisons exist, and most of them put Spark at a disadvantage before the first query runs. Only
four of them run Spark on more than one node: Coiled's 2024 TPC-H study, Data Minded's 2023 TPC-DS post, Polars' June
2026 PySpark post and Sail's documentation, whose cluster runs are Sail-only
([Coiled](https://docs.coiled.io/blog/tpch),
[Data Minded](https://medium.com/datamindedbe/use-dbt-and-duckdb-instead-of-spark-in-data-pipelines-9063a31ea2b5),
[Polars](https://pola.rs/posts/polars-pyspark-benchmarks/),
[Sail](https://docs.lakesail.com/sail/main/introduction/benchmark-results/)). The rest run Spark in local mode on one
box, sometimes with a quarter of the CPUs given to the other engines: the 650 GB Delta Lake comparison gave Spark a
"Databricks Single Node Cluster" with 4 CPUs against 16 for DuckDB and Polars
([Data Engineering Central](https://dataengineeringcentral.substack.com/p/650gb-of-data-delta-lake-on-s3-polars)), and
the Iceberg taxi-rides post concedes that "Spark SQL was run in local mode and not a cluster mode"
([Medium](https://medium.com/@HumanDimension2DataEngineering/duckdb-vs-spark-on-iceberg-1-billion-nyc-taxi-rides-84d143399a25)).
The familiar "DuckDB is 10 to 100 times faster than Spark" claim comes almost entirely from that configuration.

Where Spark ran on a real cluster, the gap shrinks to a small multiple or reverses. Polars measured itself **about 6.4
times faster than PySpark on a single node but about 3.2 times faster on a distributed cluster** at PDS-H SF-1000,
though it doesn't give Spark's node configuration ([Polars](https://pola.rs/posts/polars-pyspark-benchmarks/)). Coiled,
the only third-party study to run all four engines on the same queries from 10 GB to 10 TB, found Spark "very
out-performed at small scale by everyone (by about 10x+)" but concluded that at 10 TB on clusters the choice is "Dask or
Spark", with Dask about twice as fast as Spark. Its summary is that "Dask and Spark can easily get 5x speed increases
over DuckDB at a 10x hardware cost difference" ([Coiled](https://docs.coiled.io/blog/tpch)). That is a cost ratio, not
equal spend. Coiled sells hosted Dask, just as Polars, DuckDB and Sail each publish benchmarks their own engine wins, so
every multi-engine result in this literature comes from a party with a stake in it.

The single-machine numbers that do fit in RAM are consistent. On one c7a.24xlarge with 192 GB at SF-100, Polars' 2025
run totaled **DuckDB 19.65 s, Polars streaming 23.94 s, PySpark 312.43 s and Dask 548.52 s**
([Polars](https://pola.rs/posts/benchmarks/)). Sail's run on a 128 GB r8g.4xlarge shows why Spark trails even when data
fits: at SF-100, Spark 4.2.0 took 534.78 s, peaked at 72 GB and still wrote 115 GB of shuffle spill
([Sail](https://docs.lakesail.com/sail/main/introduction/benchmark-results/)).

| Study                                                                                                                              | Engines                    | Largest data vs RAM                            | Spark topology            | Equal spend?     |
| ---------------------------------------------------------------------------------------------------------------------------------- | -------------------------- | ---------------------------------------------- | ------------------------- | ---------------- |
| [Coiled 2024](https://docs.coiled.io/blog/tpch)                                                                                    | All four                   | ~6x (100 GB on 16 GB laptop); 10 TB vs 512 GiB | Local and 16 to 320 nodes | No (cost ratio)  |
| [Polars June 2025](https://pola.rs/posts/benchmarks/)                                                                              | All four + pandas          | Fits (SF-100 on 192 GB)                        | One machine               | No               |
| [Polars June 2026](https://pola.rs/posts/polars-pyspark-benchmarks/)                                                               | Polars, PySpark            | SF-1000 on 512 GB                              | Cluster, config unstated  | Equal resources  |
| [Polars July 2026](https://pola.rs/posts/single-node-vs-distributed)                                                               | Polars only                | SF-1000                                        | n/a                       | "Priced similar" |
| [Ibis 2024](https://ibis-project.org/posts/1tbc/)                                                                                  | DuckDB, DataFusion, Polars | ~4x (407 GB Parquet on 96 GiB)                 | None                      | No               |
| [Kuiper et al. 2025](https://www.vldb.org/pvldb/vol18/p2748-kuiper.pdf)                                                            | DuckDB, HyPer, Umbra       | ~30x (SF-1000 on 32 GB)                        | None                      | No               |
| [codecentric 2026](https://codecentric.de/en/knowledge-hub/blog/duckdb-vs-polars-performance-and-memory-with-massive-parquet-data) | DuckDB, Polars             | ~60x, scans only                               | None                      | No               |
| [Data Minded 2023](https://medium.com/datamindedbe/use-dbt-and-duckdb-instead-of-spark-in-data-pipelines-9063a31ea2b5)             | DuckDB, Spark              | ~3x (TPC-DS SF-100 on 32 GB)                   | Driver + 1 to 2 executors | No               |

## Past RAM, the engines split into graceful and ungraceful

The clearest qualitative finding is Coiled's: Spark and Polars "failed ungracefully, grinding machines to a halt," while
Dask and DuckDB "degraded decently even when not optimally configured," and "Spark also performs poorly when given far
less memory than the data it has to process" ([Coiled](https://docs.coiled.io/blog/tpch)). That evidence is from 2024,
and two of the four engines have changed their out-of-core design since.

**DuckDB degrades most gracefully, and its exceptions are known.** On a 32 GB machine at TPC-H SF-1000, roughly 30 times
RAM, DuckDB's slowest query was Q9 at about 241 s, and the authors note that "only queries 9, 13, and 18 require
out-of-core processing for DuckDB, and despite spilling to storage, their execution time is not much higher." In the
same paper HyPer timed out on four queries and Umbra "cannot process larger-than-memory intermediates"
([Kuiper et al., PVLDB 2025](https://www.vldb.org/pvldb/vol18/p2748-kuiper.pdf)). At about 4 times RAM on a laptop,
DuckDB ran 22 of 22 queries while Polars managed 13, with "8 failing due lack of memory"
([Ibis](https://ibis-project.org/posts/1tbc/)). DuckDB still fails in three ways. Version 0.7.1 went out of memory on
TPC-DS Q64 at 3 times RAM "even on larger instances," a result that predates the external hash join
([Data Minded](https://medium.com/datamindedbe/use-dbt-and-duckdb-instead-of-spark-in-data-pipelines-9063a31ea2b5)). The
docs still list queries with "multiple blocking operators," holistic aggregates such as `string_agg()` or ordered
aggregates, and "very little available memory compared to the dataset size" as causes of a clean `Out of Memory Error`
([DuckDB](https://duckdb.org/docs/2.0/guides/troubleshooting/oom_errors.html)). And because the 80% default
`memory_limit` "only applies to the buffer manager," untracked allocations can push the process past the container limit
and into the kernel OOM killer ([DuckDB limits](https://duckdb.org/docs/2.0/operations_manual/limits.html)). DuckDB 2.0
sizes that limit from the lower of system memory and the cgroup v1 or v2 limit, so it fits itself to a `docker --memory`
container without configuration ([config.cpp](https://github.com/duckdb/duckdb/blob/v2.0.1/src/main/config.cpp)). Spill
is capped at 90% of free disk by default.

**Polars 2.x is a different engine from the one the published failures describe.** The 2.0 release turned out-of-core
spilling on by default at 80% of available RAM and set a 64 GB disk budget
([Polars py-2.0.0](https://github.com/pola-rs/polars/releases/tag/py-2.0.0)). Version 2.1 added spilling group-by with
shuffles ([py-2.1.0](https://github.com/pola-rs/polars/releases/tag/py-2.1.0)), and 2.2 added out-of-core joins with a
fully spillable build side ([py-2.2.0](https://github.com/pola-rs/polars/releases/tag/py-2.2.0)). The default
`engine="auto"` now resolves to streaming
([frame.py](https://github.com/pola-rs/polars/blob/py-2.2.0/py-polars/src/polars/lazyframe/frame.py)). Two traps remain.
Operations the streaming engine doesn't implement fall back silently to the in-memory engine
([Polars user guide](https://docs.pola.rs/user-guide/concepts/streaming/)), which can blow through the container limit,
since the built-in OOM-kill threshold is off by default. And the 64 GB disk budget aborts any query that spills more
with "spilled data exceeded the out-of-core disk budget"
([utils.rs](https://github.com/pola-rs/polars/blob/main/crates/polars-python/src/utils.rs)), a ceiling a 5 to 20 times
RAM test at a few hundred GB will reach. Spill goes to `/var/tmp/polars-{USER}/spill`, deliberately never tmpfs
([spill_path.rs](https://github.com/pola-rs/polars/blob/py-2.2.0/crates/polars-config/src/spill_path.rs)), which inside
a container means the writable layer unless a volume is mounted there. No third party has yet tested Polars 2.x past RAM
with joins.

**Dask fails slowly and noisily.** Each worker spills least-recently-used data at 60% of its memory limit, spills harder
at 70%, pauses new tasks at 80% and is killed by its nanny at 95%, after which "all unique data on the worker will be
lost and will need to be recomputed" ([Dask](https://distributed.dask.org/en/stable/worker-memory.html)). The scheduler
retries a task three times before marking it bad
([distributed.yaml](https://github.com/dask/distributed/blob/2026.11.0/distributed/distributed.yaml)). `LocalCluster`
splits memory evenly across worker processes and reads cgroup limits, so many workers on one box each get a small slice,
and unmanaged memory such as interpreter heap and fragmentation trips the pause and kill thresholds early
([local.py](https://github.com/dask/distributed/blob/2026.11.0/distributed/deploy/local.py)). Spill goes to `/tmp` with
no size cap, and the P2P shuffle, the default with a distributed client and pyarrow, raises `P2POutOfDiskError` when its
disk fills
([shuffle/_exceptions.py](https://github.com/dask/distributed/blob/2026.11.0/distributed/shuffle/_exceptions.py)). From
the outside the pause stage looks like a hang.

**Spark's behavior is set almost entirely by its configuration.** `spark.driver.memory` defaults to `1g` and must be
passed at JVM launch through `--driver-memory`; in local mode the driver does all the work
([Spark configuration](https://spark.apache.org/docs/latest/configuration.html)). Spark reads no cgroup limit, so an
unconfigured run on a large container under-uses its memory and spills heavily to `spark.local.dir`, which defaults to
`/tmp`. Execution memory is 60% of heap minus 300 MiB, shared with storage, and the tuning guide's remedy for
`OutOfMemoryError` is more parallelism, not more memory
([Spark tuning](https://spark.apache.org/docs/latest/tuning.html)). Set the heap too close to the container limit and
the kernel kills the JVM with exit code 137 before Spark can raise `UNABLE_TO_ACQUIRE_MEMORY`. The `memoryOverhead`
settings that guard against this apply only on YARN and Kubernetes.

## Equal-spend scale-out trades shuffle cost for aggregate bandwidth

The framing comes from McSherry, Isard and Murray's COST metric, "the hardware configuration required before the
platform outperforms a competent single-threaded implementation"; they found that many systems had "a surprisingly large
COST, often hundreds of cores"
([HotOS 2015](https://www.usenix.org/conference/hotos15/workshop-program/presentation/mcsherry)). In their graph
experiments one laptop thread finished in 110 s and 256 s against 249 to 857 s for 128-core Spark, GraphX, Giraph and
GraphLab ([McSherry](https://www.frankmcsherry.org/graph/scalability/cost/2015/01/15/COST.html)). Applied here, the fair
baseline for four small nodes is one node of the same total price running the best single-node engine, not the same
distributed engine on one node.

Only two studies test that baseline directly. Appuswamy et al. at Microsoft Research found that a 32-core, 512 GB
scale-up server "outperforms an 8-node scale-out configuration, also with 32 cores, on 9 out of 11 jobs and is within
11% for the other two," with better performance per dollar than a 16-node cluster on every job. The exception was data
that wouldn't fit: "the scale-up machine cannot sort significantly more than 100 GB without running out of memory"
([SoCC 2013](https://microsoft.com/en-us/research/wp-content/uploads/2016/02/a20-appuswamy.pdf)). That covered Hadoop
only. Polars' July 2026 post is the modern equivalent and also covers one engine: one m8i.32xlarge against 32
m8i.xlarge, "priced similar on AWS," at SF-1000 read from S3. Distributed came out **"slightly faster than single node
overall."** It won the I/O-bound Q6, Q14 and Q15 "a lot," helped by per-instance network bursts up to 12.5 Gbps on 32
small nodes against 50 Gbps sustained on one big one, and lost the join-heavy Q8 and Q9 "much" to the shuffle. On a
single-NUMA r8i.16xlarge, single node was faster "on most queries," because the two-socket m8i.32xlarge suffered from
Polars' streaming engine "stealing work across NUMA nodes" ([Polars](https://pola.rs/posts/single-node-vs-distributed)).

Those two results define what scale-out buys at equal spend. It buys **N times the local disk, memory bandwidth and
network interfaces**, which pays off on scans and partial aggregates and removes spilling once the working set fits in
summed RAM. It costs a shuffle of roughly (N−1)/N of the join input across the network, plus serialization, scheduler
round trips and a straggler barrier at every stage. On a single box the same bytes move through memory. Which effect
wins depends on confounders that no cross-engine study has controlled: burst network credits that favor many small
instances on short runs, NUMA penalties that hurt big ones, and S3 reads versus local NVMe. Whether aggregate cluster
bandwidth beats one machine's NVMe is still argued without measurements; a 2025 Hacker News thread split between
"aggregate storage bandwidth will almost certainly be higher than any single network link" and the reply that the right
comparison is "bisection bandwidth" ([HN](https://hn.svelte.dev/item/45920881)).

Engine choice narrows the scale-out arm. Spark standalone and Dask's CLI run across plain VMs as ordinary processes
([Spark](https://spark.apache.org/docs/latest/spark-standalone.html),
[Dask](https://docs.dask.org/en/stable/deploying-cli.html)). Open-source Polars is single-node; its distributed engine
ships only in the commercial Polars Nanook, formerly Polars Cloud, free up to 2,000 vCPU-hours a month
([Polars pricing](https://pola.rs/pricing/)). Plain DuckDB has no multi-node execution. DeepSeek's MIT-licensed
smallpond runs DuckDB over Ray Core and sorted 110.5 TiB in about 30 minutes on 50 compute nodes
([smallpond](https://github.com/deepseek-ai/smallpond)), and Sail documents cluster mode only on Kubernetes
([Sail](https://github.com/lakehq/sail)). An equal-spend test of the four open-source engines therefore pits Spark and
Dask clusters against DuckDB and Polars on the big node.

## The rentable ceiling is 32 TB, but the practical one is 3 to 6 TiB

All three clouds top out at about 32 TB of RAM on Intel Sapphire Rapids, and each puts its largest machine behind some
form of sales contact. Prices below are on-demand Linux in us-east-1, East US and us-central1, read from each provider's
price feed on December 8, 2026.

| Provider | Largest machine          | vCPU / RAM         | Public on-demand price | Purchase terms                                                                                                                                          |
| -------- | ------------------------ | ------------------ | ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| AWS      | u7inh-32tb.480xlarge     | 1,920 / 32 TiB     | None                   | "Reach out your AWS account team" ([AWS](https://aws.amazon.com/ec2/instance-types/u7i/))                                                               |
| AWS      | u7in-32tb.224xlarge      | 896 / 32 TiB       | $360.99/h              | Same page; EBS only                                                                                                                                     |
| Azure    | Standard_M896ixds_32_v3  | 896 / 30,400 GiB   | $410.40/h              | "Isolated … dedicated to a single customer" ([Azure](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/memory-optimized/mdsv3-vhm-series)) |
| Azure    | Standard_M1792ixds_32_v3 | 1,792 / 30,400 GiB | None                   | No retail price in any region                                                                                                                           |
| GCP      | x4-1920-32t-metal        | 1,920 / 32 TB      | None                   | "Contact your Google Cloud account manager" ([GCP](https://docs.cloud.google.com/compute/docs/memory-optimized-machines))                               |

The machines an ordinary account can launch without "contact sales," "evaluation only" or "isolated" wording are
smaller. **AWS x8i.96xlarge offers 384 vCPU and 6 TiB for $48.74/h, Azure's M832is_16_v3 832 vCPU and 15,200 GiB for
$163.86/h, and GCP's m4-ultramem-224 224 vCPU and 5,952 GiB for $41.46/h**; the cheapest 384-vCPU, 3 TiB shape is GCP
c4d-highmem-384 at $23.91/h, with AWS r8i.96xlarge close behind at $26.67/h
([AWS price map](<https://b0.p.awsstatic.com/pricing/2.0/meteredUnitMaps/ec2/USD/current/ec2-ondemand-without-sec-sel/US%20East%20(N.%20Virginia)/Linux/index.json>),
[Azure M family](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/memory-optimized/m-family),
[GCP pricing](https://cloud.google.com/products/compute/pricing/general-purpose)). RAM runs about $6 to $14 per TiB-hour
at every tier, so the penalty for going big is the absolute hourly rate and the purchase friction, not a per-GB premium.
These figures leave out quotas: default per-region vCPU quotas on new accounts sit well below 384.

For an out-of-core engine, spill disk matters as much as RAM, and the two live on different machine families. None of
the memory giants carries real local NVMe: AWS U7i is EBS-only, GCP X4 has no local SSD, and Azure's VHM has a 4 TiB
temp disk. The largest local stores sit on storage-optimized shapes: **GCP z4m-highmem-192 with 168,000 GiB of Titanium
SSD and 1,488 GB of RAM at $39.54/h, Azure L160iaos_v5 with 138 TB at $26.82/h, and AWS i8ge.48xlarge with 120 TB and
1.5 TiB of RAM at $22.78/h**
([GCP storage-optimized](https://docs.cloud.google.com/compute/docs/storage-optimized-machines),
[Azure Laosv5](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/storage-optimized/laosv5-series)).
DuckDB's SF-100,000 run used the cheaper i8g.48xlarge with 45 TB of NVMe, now $16.47/h
([DuckDB](https://duckdb.org/2025/10/09/benchmark-results-14-lts.html)). Public DuckDB results stop at 1.5 TB of RAM, 20
times below the 32 TB ceiling, so DuckDB on the memory giants is untested in public. For the medium range this report
covers, it doesn't need to be: an ordinary on-demand machine already holds a few terabytes in RAM, and a 1.5 TiB box
with fast NVMe has handled 100 times that.

## A Hetzner CCX test costs a few euros and fills both gaps

The two missing experiments are a four-engine sweep of data size against fixed RAM, with joins, recording time, spill
volume and failure mode, and an equal-spend comparison of one big node against several small ones across engines.
Hetzner's dedicated-vCPU CCX line makes the second cheap, because from CCX33 upward its price is close to uniform per
vCPU at 4 GB of RAM per vCPU ([Hetzner](https://www.hetzner.com/cloud/general-purpose)).

| Type  | vCPU | RAM    | NVMe   | HEL1 EUR/h | FSN1/NBG1 EUR/h |
| ----- | ---- | ------ | ------ | ---------- | --------------- |
| CCX33 | 8    | 32 GB  | 240 GB | 0.1883     | 0.2219          |
| CCX43 | 16   | 64 GB  | 360 GB | 0.3758     | 0.4423          |
| CCX53 | 32   | 128 GB | 600 GB | 0.7259     | 0.8550          |
| CCX63 | 48   | 192 GB | 960 GB | 1.1618     | 1.3678          |

Prices exclude VAT and the €0.0008/h Primary IPv4, and come from Hetzner's own price feed
([live_data_prices.json](https://www.hetzner.com/_resources/app/data/app/live_data_prices.json)); Helsinki has been 15%
cheaper than other locations since November 10, 2026
([Hetzner](https://www.hetzner.com/pressroom/price-reduction-cloud-servers-in-helsinki-now-15-percent-cheaper/)). The
two cleanest equal-spend pairs match vCPU and RAM exactly: **one CCX53 against four CCX33s costs 3.8% more for the small
set, and one CCX63 against three CCX43s costs 3.0% less**, and in both the small set gets more total NVMe (960 against
600 GB, and 1,080 against 960 GB). The smallest sizes break the symmetry: CCX13 and CCX23 cost about 24% more per vCPU,
so four CCX23s against one CCX53 is not equal spend at all. Billing is hourly with every started hour rounded up
([Hetzner billing](https://docs.hetzner.com/cloud/billing/faq/)), so three hours of CCX53 plus three of four CCX33s in
Helsinki costs about **€4.44 before VAT**. Private-network traffic is free, but Hetzner publishes no per-VM private
bandwidth or NVMe throughput figure; the only number is the hosts' two bonded 10 Gb/s uplinks shared by all VMs
([Hetzner network stack](https://www.hetzner.com/blog/the-hetzner-cloud-network-stack-history-and-technical-overview/)),
so the shuffle budget has to be measured with iperf3 and fio on the actual servers. New accounts have a default resource
limit that can be raised only after a month's tenure and a paid invoice
([Hetzner FAQ](https://docs.hetzner.com/cloud/servers/faq/)), which may block four large servers at once.

Disk, not RAM, sets the scale factor ceiling on these machines. TPC-H Parquet runs about 38 GB at SF-100 and 379 GB at
SF-1000 ([DataFusion](https://datafusion.apache.org/blog/2025/04/10/fastest-tpch-generator/)), so SF-1000 on a CCX53
leaves little of its 600 GB for spill, while SF-300 (roughly 110 GB, interpolated) gives a sweep from below RAM to
several times it on CCX33 and CCX53 with room to spare.

The tooling is settled. **tpchgen-cli 4.0.0** (Apache-2.0, now at `datafusion-contrib/tpcgen-rs`) produces output it
claims is "byte-for-byte identical with the reference generators," using roughly constant memory: SF-100 Parquet in 1
min 14 s and SF-1000 in 10 min 26 s with about 5 GB of peak RAM, against 17 min 48 s for DuckDB's extension at SF-100
and an out-of-memory failure needing 647 GB at SF-1000
([tpchgen-cli](https://github.com/datafusion-contrib/tpcgen-rs/blob/main/tpchgen-cli/README.md)). Its `--parts` flag
writes multi-file output that Spark and Dask parallelize over, and DuckDB's own docs recommend it for "fully
TPC-compliant datasets" ([DuckDB](https://duckdb.org/docs/2.0/core_extensions/tpch.html)). For queries,
`pola-rs/polars-benchmark` (Apache-2.0, active through November 2026) covers Polars, DuckDB, Dask and PySpark, but its
answer checking runs only at SF-1, its PySpark defaults are `local[*]` with a 2 GB driver, and its Dask code uses the
threaded scheduler rather than a distributed cluster ([polars-benchmark](https://github.com/pola-rs/polars-benchmark)).
All three need changing for a fair test. Current versions are DuckDB 2.0.1, Polars 2.2.0, Dask 2026.11.0 and PySpark
4.3.0; Python 3.12 or 3.13 satisfies all four ([PyPI](https://pypi.org/project/pyspark/)).

Publishing results means following TPC Policies v6.20. Section 8.1.5 requires a fixed disclaimer: "This workload is
derived from the TPC-H Benchmark and is not comparable to published TPC-H Benchmark results, as this implementation does
not comply with all requirements of the TPC-H Benchmark." Section 8.1.4 bans TPC primary and optional metrics such as
QphH in derived work and requires TPC's written permission to use the benchmark name in relation to it, and section 8.3
requires every deviation to be noted
([TPC Policies v6.20](https://www.tpc.org/TPC_Documents_Current_Versions/pdf/Policies_v6.20.pdf)). PDS-H's README is a
working example of compliant naming ([polars-benchmark](https://github.com/pola-rs/polars-benchmark)). The parsed text
of §8.1.4 was partly garbled, so its exact naming requirement should be checked against the PDF itself before
publishing.

## Conclusion

The question has shifted from "when does data outgrow one machine" to "when does one machine's failure mode or bandwidth
outgrow the workload." At tens of GB to a few TB, capacity stopped being the binding constraint years ago; what decides
the outcome is whether the engine spills without falling over, whether the spill disk is big enough, and whether the
query is dominated by scans, where many network cards help, or by joins, where the shuffle hurts. The published evidence
is lopsided toward Spark in local mode and toward each vendor's own engine, and the out-of-core rewrites in Polars 2.x
and DuckDB 2.0 have made most of the larger-than-RAM results older than a year obsolete.

The most useful experiment no one has run is cheap. A Hetzner CCX53 against four CCX33s, with all four engines
configured explicitly for memory, threads and spill directory, swept from SF-30 to SF-300 with joins, would answer both
open questions at about €4.44 per three-hour pass of both setups in Helsinki. The result to watch is where the curves
cross: the data-to-RAM ratio at which each single-node engine first errors, is OOM-killed or thrashes, compared against
how much of the Spark and Dask clusters' advantage survives the shuffle on a shared 10 Gb/s network.
