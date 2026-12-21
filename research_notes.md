# Research notes

Findings from the research for [the post](https://guyc.at/blog/spark-or-duckdb/) that it
doesn't use, checked on December 8, 2026.

## Earlier comparisons

- Most published comparisons run Spark on one machine. Only Coiled, Data Minded's 2023
  post and Polars' June 2026 post ran it on more than one node. Sail's documentation has
  cluster runs, but of Sail alone.
- Some single-machine setups also short Spark. A 650 GB Delta Lake comparison gave Spark
  a "Databricks Single Node Cluster" with 4 CPUs against 16 for DuckDB and Polars
  ([Substack](https://dataengineeringcentral.substack.com/p/650gb-of-data-delta-lake-on-s3-polars)).
  An Iceberg post admits "Its unfair as Spark SQL was run in local mode and not a
  cluster mode"
  ([Medium](https://medium.com/@HumanDimension2DataEngineering/duckdb-vs-spark-on-iceberg-1-billion-nyc-taxi-rides-84d143399a25)).
- At PDS-H scale factor 1,000, Polars measured itself "~6.4x faster than PySpark on a
  single node" and "~3.2x faster than PySpark on a distributed cluster."
  ([Polars](https://pola.rs/posts/polars-pyspark-benchmarks/))
- Polars' one-node-against-32 test found that its streaming engine lost time on the
  two-socket m8i.32xlarge because it was "stealing work across NUMA nodes." On a
  single-socket r8i.16xlarge, one node won "on most queries."
  ([Polars](https://pola.rs/posts/single-node-vs-distributed))
- On TPC-DS at scale factor 100 on 32 GB machines, DuckDB 0.7.1 ran out of memory on
  Q64, "even on larger instances," while Spark finished it in 324.72 s.
  ([Data Minded](https://medium.com/datamindedbe/use-dbt-and-duckdb-instead-of-spark-in-data-pipelines-9063a31ea2b5),
  [results](https://raw.githubusercontent.com/nclaeys/tpcds-dbt-benchmarks/main/README.md))
- Ibis ran TPC-H scale factor 1,024 (about 407 GB of Parquet) on a 96 GiB laptop in
  2024: DuckDB finished 22 of 22 queries and Polars 13, with "8 failing due lack of
  memory." ([Ibis](https://ibis-project.org/posts/1tbc/))
- At scale factor 1,000 on a 32 GB machine, DuckDB's external hash join kept its slowest
  query near 241 s, while HyPer "times out after 1,000 seconds for queries 7, 9, 10, and
  18" and Umbra "cannot process larger-than-memory intermediates."
  ([Kuiper et al., PVLDB 2025](https://www.vldb.org/pvldb/vol18/p2748-kuiper.pdf))
- Sail's docs show Spark 4.2.0 writing 115 GB of shuffle spill on TPC-H scale factor 100
  on a 128 GB machine where it peaked at 72 GB.
  ([Sail](https://docs.lakesail.com/sail/main/introduction/benchmark-results/))
- A 2013 Microsoft Research paper found a 32-core server beat an 8-node, 32-core Hadoop
  cluster "on 9 out of 11 jobs" and gave better performance per dollar than a 16-node
  cluster on all of them.
  ([Appuswamy et al.](https://microsoft.com/en-us/research/wp-content/uploads/2016/02/a20-appuswamy.pdf))
- MotherDuck's Jordan Tigani wrote that "90% of queries processed less than 100 MB of
  data" for customers spending over $1,000 a year.
  ([MotherDuck](https://motherduck.com/blog/big-data-is-dead/))

## How each engine handles memory

- DuckDB 2.0 sets `memory_limit` to 80% of the smaller of system memory and the cgroup
  limit
  ([config.cpp](https://github.com/duckdb/duckdb/blob/v2.0.1/src/main/config.cpp)). The
  limit "only applies to the buffer manager"
  ([limits](https://duckdb.org/docs/2.0/operations_manual/limits.html)), and
  `string_agg()` and aggregates with an `ORDER BY` can't spill
  ([tuning](https://duckdb.org/docs/2.0/guides/performance/how_to_tune_workloads.html)).
- Polars 2.x runs `engine="auto"` on the streaming engine
  ([frame.py](https://github.com/pola-rs/polars/blob/py-2.2.0/py-polars/src/polars/lazyframe/frame.py))
  and spills by default once memory passes 80% of the cgroup limit, with a 64 GB disk
  budget
  ([config](https://github.com/pola-rs/polars/blob/py-2.2.0/crates/polars-config/src/lib.rs)).
  Operations the streaming engine lacks fall back to the in-memory engine without a
  warning ([user guide](https://docs.pola.rs/user-guide/concepts/streaming/)).
  Out-of-core joins arrived in 2.2
  ([release](https://github.com/pola-rs/polars/releases/tag/py-2.2.0)).
- A Dask worker spills at 60% of its memory limit, pauses at 80% and is restarted at
  95%, and its spill has no size cap by default
  ([worker memory](https://distributed.dask.org/en/stable/worker-memory.html),
  [config](https://github.com/dask/distributed/blob/2026.11.0/distributed/distributed.yaml)).
  With a distributed client and pyarrow installed, shuffles default to P2P, which stages
  data on disk ([utils.py](https://github.com/dask/dask/blob/2026.11.0/dask/utils.py)).
- Spark gives execution and storage 60% of what's left of the heap after 300 MiB
  ([tuning](https://spark.apache.org/docs/latest/tuning.html)), spills to
  `spark.local.dir`, which defaults to `/tmp`, and applies `memoryOverhead` only on YARN
  and Kubernetes
  ([configuration](https://spark.apache.org/docs/latest/configuration.html)).

## Running one query on several machines

- Spark standalone, Dask, Sail, Daft and DeepSeek's smallpond can all spread a query
  over several machines as open source. Sail documents cluster mode only on Kubernetes
  ([Sail](https://github.com/lakehq/sail)), and Daft and smallpond run on Ray
  ([Daft](https://github.com/Eventual-Inc/Daft),
  [smallpond](https://raw.githubusercontent.com/deepseek-ai/smallpond/main/docs/source/getstarted.rst)).
- Open-source Polars runs on one machine. Its distributed engine is in Polars Nanook,
  the commercial platform called Polars Cloud until November 2026.
  ([pricing](https://pola.rs/pricing/),
  [rename](https://pola.rs/posts/polars-cloud-becomes-polars-nanook/))
- Hetzner's VM hosts mostly have "two 10 Gb/s uplink interface[s]," and Hetzner
  publishes no per-server network bandwidth.
  ([Hetzner](https://www.hetzner.com/blog/the-hetzner-cloud-network-stack-history-and-technical-overview/))
  Its private networks use a 1450-byte MTU.
  ([Hetzner docs](https://docs.hetzner.com/networking/networks/technical-concepts/architecture/))
- In Helsinki, four CCX33s cost about 4% more than one CCX53 with the same cores and
  memory, and three CCX43s about 3% less than one CCX63.
  ([prices](https://www.hetzner.com/_resources/app/data/app/live_data_prices.json))
- Hetzner bills by the hour and rounds every started hour up
  ([billing](https://docs.hetzner.com/cloud/billing/faq/)), and cut Helsinki prices by
  15% on November 10, 2026
  ([Hetzner](https://www.hetzner.com/pressroom/price-reduction-cloud-servers-in-helsinki-now-15-percent-cheaper/)).
  Raising a new account's resource limit takes a month with the account and a paid
  invoice ([FAQ](https://docs.hetzner.com/cloud/servers/faq/)).

## The largest machines

- AWS's 32 TiB u7in-32tb.224xlarge costs $360.99 an hour on demand in us-east-1
  ([AWS](https://aws.amazon.com/ec2/instance-types/u7i/)). Azure's largest priced
  machine, the Standard_M896ixds_32_v3 with 30,400 GiB, costs $410.40 an hour in East US
  and is dedicated to a single customer.
  ([Azure](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/memory-optimized/mdsv3-vhm-series))
- Memory costs roughly $6 to $14 per TiB per hour across these machines. Google's
  c4d-highmem-384, with 384 vCPUs and 3,024 GiB, was the cheapest of that size found, at
  $23.91 an hour in us-central1.
  ([Google pricing](https://cloud.google.com/products/compute/pricing/general-purpose))
- The machines with the most memory have little or no local disk: AWS U7i is EBS-only,
  Google X4 has no local SSD and Azure's largest has a 4 TiB temporary disk. The most
  local NVMe is on other machines: 168,000 GiB on Google's z4m-highmem-192, 138 TB on
  Azure's Standard_L160iaos_v5 and 120 TB on AWS i7ie, i8ge and i9ge.
  ([Google](https://docs.cloud.google.com/compute/docs/storage-optimized-machines),
  [Azure](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/storage-optimized/laosv5-series))
- No DuckDB, DuckDB Labs or MotherDuck results were found on the 6 to 32 TB machines.

## Generating TPC-H data

- tpchgen-cli generated scale factor 100 as Parquet in 1 min 14 s, against 17 min 48 s
  for DuckDB's `dbgen`. At scale factor 1,000 it took 10 min 26 s, while DuckDB
  "required 647 GB of memory" and ran out.
  ([README](https://github.com/datafusion-contrib/tpcgen-rs/blob/main/tpchgen-cli/README.md))
- DuckDB's docs send users to tpchgen-cli for "fully TPC-compliant datasets." Its
  built-in `tpch_answers()` only covers scale factors 0.01, 0.1 and 1.
  ([DuckDB](https://duckdb.org/docs/2.0/core_extensions/tpch.html))
- polars-benchmark can check answers only at scale factor 1.
  ([settings.py](https://github.com/pola-rs/polars-benchmark/blob/main/settings.py))
- TPC policy forbids TPC metrics such as QphH on results from a derived workload.
  ([TPC Policies v6.20](https://www.tpc.org/TPC_Documents_Current_Versions/pdf/Policies_v6.20.pdf))
