# Published comparisons of DuckDB, Polars, Dask and Spark for medium-sized data

Medium-sized means tens of GB to a few TB. Sources as of December 2026.

Unless stated otherwise, every source below was opened and read. Where a page was blocked or paywalled, it is marked.
The "data vs RAM" judgement compares the dataset's nominal size to the machine's RAM. Columnar Parquet plus column
pruning means the bytes actually read can be much smaller (see the 650GB caveat below).

## Inventory: what each comparison measured

### Takeaway

About a dozen relevant studies exist. Only Coiled (2024), the Data Minded TPC-DS post (2023), Polars' PySpark post
(June 2026) and Sail's TPC-DS run put Spark on more than one node. Most others run Spark in local or single-node mode on
one machine. Only Polars' July 2026 post holds two configurations at roughly the same price, and it compares Polars with
itself, not across engines.

### Cited Findings

**1. Coiled, "DataFrames at Scale Comparison: TPC-H" (May 14, 2024; Hendrik Makait, Sarah Johnson, Matthew Rocklin; a
June 17, 2025 note says Polars' streaming engine has since been rewritten)** —
[Coiled](https://docs.coiled.io/blog/tpch)

- Engines: Spark, Dask, DuckDB, Polars. No versions are stated on the page, and the repo README doesn't give them either
  ([coiled/benchmarks tpch at the pinned commit](https://github.com/coiled/benchmarks/tree/13ebb9c72b1941c90b602e3aaea82ac18fafcddc/tests/tpch)).
- Benchmark: TPC-H-derived queries at 10 GB and 100 GB locally, and 10 GB, 100 GB, 1 TB and 10 TB on AWS.
- Local hardware: an M1 MacBook Pro with 8 cores and 16 GB RAM. Spark ran locally with `spark.driver.memory` 10g.
- Cloud single-machine runs (DuckDB, Polars): 1 x m6i.8xlarge (32 vCPU, 128 GiB) at 100 GB, and 1 x m6i.32xlarge (128
  vCPU, 512 GiB) at 1 TB and 10 TB.
- Cloud cluster runs (Dask, Spark), on a real multi-node cluster: 16 x m6i.large at 100 GB and 32 x m6i.xlarge at 1 TB
  and 10 TB. A 10 TB scale-out run on 320 x m6i.xlarge (1,280 vCPU) covered Dask and PySpark only.
- Spark executor memory was set to 80% of available memory. Joins: yes (TPC-H).
- Data vs RAM: local 100 GB is about 6x the 16 GB of RAM, so Polars ran in streaming mode "due to being memory
  constrained". In the cloud, 1 TB and 10 TB exceed the 512 GiB machine.
- Per-scale numbers appear only in charts. The text says Spark was "very out-performed at small scale by everyone (by
  about 10x+)" and that Dask beat Spark "by about 2x" at large scale. It also says "Dask and Spark can easily get 5x
  speed increases over DuckDB at a 10x hardware cost difference."

**2. Polars, "Updated PDS-H benchmark results (May 2025)" (published June 1, 2025)** —
[pola.rs](https://pola.rs/posts/benchmarks/)

- Engines: Polars 1.30.0 (streaming and in-memory), DuckDB 1.3.0, Dask 2025.5.1, PySpark 4.0.0 and pandas 2.2.3.
- Benchmark: PDS-H (TPC-H-derived, with joins) at SF-10 and SF-100.
- Hardware: one AWS c7a.24xlarge (96 vCPU, 192 GB). PySpark driver and executor memory were each 100g, and the page
  doesn't say local or cluster mode. All runs are on that single machine.
- Data vs RAM: SF-100 is about 100 GB of CSV on 192 GB of RAM, so the data fits. Only pandas hit "OOM failures on higher
  scale factors".
- SF-10 totals: Polars streaming 3.89 s, DuckDB 5.87 s, Polars in-memory 9.68 s, Dask 46.02 s, PySpark 120.11 s, pandas
  365.71 s.
- SF-100 totals: DuckDB 19.65 s, Polars streaming 23.94 s, Polars in-memory 152.27 s, PySpark 312.43 s, Dask 548.52 s.

**3. Polars, "Polars vs PySpark" (June 16, 2026)** — [pola.rs](https://pola.rs/posts/polars-pyspark-benchmarks/)

- Engines: Polars 1.41.1, Polars Cloud 0.8.0 and PySpark 4.0.1.
- Benchmark: PDS-H at SF-1000 (about 1 TB of CSV). Each run was repeated three times and the fastest kept.
- Hardware: single node is one "m8id.32xlarge (128 vCPUs, 512 GB RAM, 2.7 TB SSD)". Distributed is "32 * m8id.xlarge (4
  vCPUs, 16 GB RAM, 240 GB)", with "the same total vCPUs, RAM and storage as single node". Spark ran "on a distributed
  cluster", but the page doesn't give Spark's own node configuration.
- Results: "Polars is ~6.4x faster than PySpark on a single node, ranging from 3x to 38x faster per query." Distributed:
  "Polars is ~3.2x faster than PySpark on a distributed cluster, ranging from 1.6x to 7.7x faster per query."
- The post states that "we can't compare the results from single and distributed runs" because the distributed runs
  include S3 network I/O.

**4. Polars, "Single node vs distributed" (July 14, 2026; Chiel Peters, Ritchie Vink)** —
[pola.rs](https://pola.rs/posts/single-node-vs-distributed)

- Engine: Polars only (versions not stated). Benchmark: PDS-H at SF-1000, read directly from S3, with network I/O in the
  timings.
- Hardware: 1 x m8i.32xlarge (128 vCPU, 512 GB, 50 Gbps sustained) versus 32 x m8i.xlarge (4 vCPU, 16 GB each, 1.88 Gbps
  baseline per instance, bursting to 12.5 Gbps). The article says "Both machines are priced similar on AWS" but gives no
  hourly prices.
- Results: distributed is "slightly faster than single node overall". Distributed is "a lot faster" on Q6, Q14 and Q15
  (I/O-bound, helped by the credit-based network bursts). Single node is "much faster than distributed" on the
  join-heavy Q8 and Q9 because of shuffle.
- A secondary run on r8i.16xlarge, a single NUMA node: "single node execution is faster on most queries, expect [sic]
  for ones with heavy read I/O". The 2-socket m8i.32xlarge suffers because "Our streaming engine is currently stealing
  work across NUMA nodes". Per-query numbers appear only in charts.

**5. Data Minded, Niels Claeys, "Use dbt and Duckdb instead of Spark in data pipelines" (April 12, 2023)** —
[Medium, read via r.jina.ai because Medium returned 403](https://medium.com/datamindedbe/use-dbt-and-duckdb-instead-of-spark-in-data-pipelines-9063a31ea2b5)

- Engines: DuckDB 0.7.1 with dbt 1.4.0, and Spark 3.2.1 on Kubernetes.
- Benchmark: TPC-DS SF-100 ("about 100 Gb as input data"), Parquet on S3. The post shows only queries 40, 70, 81 and 64.
- Hardware: "m6.2xlarge instances ... 8 vcpu and 32 Gb of RAM", plus 100 GB of disk for DuckDB temp files and Spark
  shuffle.
- Spark ran three ways: local, a driver with 1 executor, and a driver with 2 executors. That is a small real cluster of
  up to 3 pods.
- Data vs RAM: about 100 GB on a 32 GB node, roughly 3x RAM.
- Results: "Duckdb is faster for all queries except for query 64." On Q64, "Even though Duckdb flushes data to disk when
  it cannot allocate any more memory, I could not successfully execute the query due to being out of memory. The same
  thing happened when trying with larger instances." The author also says that "Adding more machines to Spark leads to
  faster results."

**6. Niels Claeys, tpcds-dbt-benchmarks repo (full TPC-DS SF-100 table, Trino vs DuckDB vs Spark)** —
[GitHub README](https://raw.githubusercontent.com/nclaeys/tpcds-dbt-benchmarks/main/README.md)

- Hardware: the README says "m.2xlarge machines, which have 8 vcpu and 32Gb of RAM and attached 100GB of disk storage".
  It also says "All except 5 queries return successfully. I need to investigate further why these 5 queries go OOM, even
  on larger instances."
- DuckDB OOM: q19, q23, q64 and q95. Spark has blanks (failures or not run) for q02, q16, q61, q70, q79 and q85. The
  README does not describe the Spark topology.
- Examples from the table (Trino / DuckDB / Spark): q04 took 354.57 / 83.04 / 545.89 s, q72 took 2863.07 / 47.15 /
  824.70 s, and q67 took 195.89 / 521.49 / 341.76 s.
- The README links a separate post, "head-to-head comparison of dbt SQL engines", which was not opened.

**7. Data Engineering Central, Daniel Beach, "650GB of Data (Delta Lake on S3). Polars vs DuckDB vs Daft vs Spark"
(November 12, 2025)** — [Substack](https://dataengineeringcentral.substack.com/p/650gb-of-data-delta-lake-on-s3-polars)

- Engines: DuckDB, Polars, Daft and PySpark, with no versions given.
- Data and query: about 650 GB of synthetic data in a Delta table on S3, and one aggregation query with no joins
  mentioned.
- Hardware: DuckDB, Polars and Daft ran on one EC2 instance with 32 GB RAM and 16 CPUs. Spark ran on a "Databricks
  Single Node Cluster" with "32GB with 4 CPUs", so the hardware isn't equal and Spark wasn't on a cluster.
- Results: DuckDB 16 min, Polars 12 min, Daft about 50 min, PySpark "over an hour". No OOM was reported.
- The author calls it "not some scientific TCP benchmark". A commenter notes that column pruning means the bytes read
  may have fit in RAM.
- HN discussion: [hn.svelte.dev item 45920881](https://hn.svelte.dev/item/45920881). Commenter wtallis wrote: "aggregate
  storage bandwidth will almost certainly be higher than any single network link". mrlongroots replied: "The appropriate
  comparison point for aggregate cluster storage bandwidth would be its bisection bandwidth." justincormack wrote:
  "Network bandwidth is not 20x storage ant more", comparing an SSD at about 10 GB/s with 100 Gb Ethernet.

**8. Vishnu Rao, "DuckDB vs Spark on Iceberg: 1 Billion NYC Taxi Rides" (May 1, 2024)** —
[Medium (403 directly, read via freedium-mirror.cfd)](https://medium.com/@HumanDimension2DataEngineering/duckdb-vs-spark-on-iceberg-1-billion-nyc-taxi-rides-84d143399a25)

- Data: 877,108,497 rows, about 16 GB compressed and "up to 32 GB uncompressed".
- Hardware: an M1 MacBook Air with 16 GB RAM, and "9GB of memory was allocated to both duckDB & Spark". Spark ran "in
  local mode".
- Queries: 16 single-table scan, filter and aggregate queries, with no joins.
- Result: "duckDB outperformed Spark SQL-Iceberg on all queries". The post's "200x" and "5000x" claims are inconsistent
  with each other.

**9. DuckDB team, "Benchmark Results for DuckDB v1.4 LTS" (October 9, 2025)** —
[duckdb.org](https://duckdb.org/2025/10/09/benchmark-results-14-lts.html)

- TPC-H SF-100,000 on one i8g.48xlarge (192 cores, 1.5 TB RAM, 12 NVMe drives in RAID-0, 45 TB). The database was about
  27 TB.
- Results: "DuckDB completed all 22 queries of the benchmark using its larger-than-memory processing". Some queries
  spilled about 7 TB. The median runtime was 1.19 h and the geomean 1.13 h.
- No other engines were compared.

**10. DuckDB, Gábor Szárnyas, NVIDIA Vera benchmark (October 16, 2026)** —
[duckdb.org](https://duckdb.org/2026/10/16/nvidia-vera-benchmark)

- TPC-H-derived SF-1000 power and throughput tests on one Vera socket (88 cores, 1,536 GB on the 2-socket box) and on
  m8id.metal-48xl (96 cores, 768 GiB).
- Versions: DuckDB 1.5.5 and 1.6.0.dev379 ("2.0.0-alpha").
- Power test geomean: 1.188-1.497 s on Vera and 1.909-2.288 s on Xeon 6.
- Data fits in RAM. No other engines were compared.

**11. Ibis, Cody Peterson, "Querying 1TB on a laptop with Python dataframes" (July 8, 2024)** —
[ibis-project.org](https://ibis-project.org/posts/1tbc/)

- Benchmark: TPC-H SF-1024, about 407 GB of Parquet, on an M2 Max laptop with 96 GiB RAM.
- Versions: duckdb 1.0.0, datafusion 38.0.1, polars-u64-idx 1.0.0. No Spark or Dask.
- Results: DuckDB 22/22 in 1,448 s total. DataFusion 17/22 (failures attributed to a since-fixed bug, with two queries
  skipped). Polars lazy 13/22, with "8 failing due lack of memory".

**12. codecentric, Niklas Niggemann, "DuckDB vs. Polars: Performance & Memory on Massive Parquet Data" (January 20,
2026, updated February 2, 2026)** —
[codecentric](https://codecentric.de/en/knowledge-hub/blog/duckdb-vs-polars-performance-and-memory-with-massive-parquet-data)

- Data: the TPC-H lineitem table from about 2 GB to about 2 TB, on an M1 Max with 32 GB RAM.
- Queries: scan, projection, filter and count, with no joins. The article "does not evaluate join-heavy or
  shuffle-intensive queries".
- Results at about 2 TB: Polars about 1 min and DuckDB about 45 s. Peak RSS was 0.5-2.4 GB for DuckDB and 1.7-23 GB for
  Polars. No OOMs.

**13. Sail docs, "Benchmark Results" (no date; TPC-H runs used Sail 0.7.0)** —
[docs.lakesail.com](https://docs.lakesail.com/sail/main/introduction/benchmark-results/)

- Single machine: TPC-H SF-100 on one r8g.4xlarge (16 vCPU, 128 GB), Spark 4.2.0 vs Sail. Spark took 534.78 s total,
  peaked at 72 GB and wrote 115 GB of shuffle spill. Sail took 52.81 s, peaked at 26 GB and wrote 0 GB.
- Cluster: Sail only, TPC-DS at 1 TB and 3 TB on 8 x r8gn.8xlarge, taking 444.32 s and 1,288.77 s. No Spark cluster
  comparison.

**14. MotherDuck PySpark API post (undated, written around DuckDB v0.9)** —
[motherduck.com](https://motherduck.com/blog/making-pyspark-code-faster-with-duckdb.md)

- Data: about 1 GB of Hacker News data, run locally.
- Results: DuckDB real 1.225 s vs PySpark 5.411 s. The post says "this blog post isn't a comprehensive benchmark". It
  isn't medium-sized data, so it has little relevance.

#### 15. Background and papers

- McSherry, Isard and Murray, "Scalability! But at what COST?" (January 15, 2015): graph workloads on 128-core Spark,
  GraphX, Giraph and GraphLab against one laptop thread. A "smarter" single thread took 110 s / 256 s on twitter_rv /
  uk_2007_05, against 249-857 s for the 128-core systems in the same table. The post's conclusion: "If you are going to
  build a big data system for others, see that it is faster than my laptop." —
  [frankmcsherry.org](https://www.frankmcsherry.org/graph/scalability/cost/2015/01/15/COST.html)
- Appuswamy et al., "Scale-up vs Scale-out for Hadoop: Time to rethink?", SoCC 2013 (Microsoft Research): see the
  equal-spend section below — [PDF](https://microsoft.com/en-us/research/wp-content/uploads/2016/02/a20-appuswamy.pdf)
- Jordan Tigani, "Big Data is Dead" (MotherDuck, undated, around 2023): "the vast majority of customers had less than a
  terabyte of data in total data storage". For customers spending over $1,000/year, "90% of queries processed less than
  100 MB of data". Also: "You might not even need to use distributed processing at all." —
  [motherduck.com](https://motherduck.com/blog/big-data-is-dead/)
- Kuiper, Groß, Boncz and Mühleisen, "Saving Private Hash Join", PVLDB 18(8), 2025: see the larger-than-RAM section —
  [PDF](https://www.vldb.org/pvldb/vol18/p2748-kuiper.pdf)
- ClickBench uses "a single flat table" of "exactly 99'997'497 records". It "allows testing distributed systems" but
  "most of the results so far have been obtained on single node setups", so it has no joins and no medium-scale sweep —
  [ClickBench README](https://raw.githubusercontent.com/ClickHouse/ClickBench/main/README.md)
- Microsoft LakeBench lists Spark, DuckDB, Polars (partial), Daft (partial) and Sail on TPC-H, TPC-DS and ClickBench. It
  publishes no engine results: "LakeBench results are not audited, endorsed, or comparable to published TPC results." —
  [GitHub](https://github.com/microsoft/LakeBench)

**Not opened (blocked or paywalled):**

- Zach Wilson and Matt Martin, "DuckDB can be 100x faster than Spark" (September 22, 2025): paywalled after the intro,
  so no setup or numbers were visible —
  [dataexpert.io](https://blog.dataexpert.io/p/duckdb-can-be-100x-faster-than-spark)

### Inferences

- Nearly every vendor-run study (Polars, DuckDB, Sail) uses TPC-H/PDS-H, and the vendor engine wins. The only
  third-party multi-engine TPC-H study that includes a real Spark cluster is Coiled's from 2024, and it predates Polars'
  new streaming engine and Spark 4.

### Gaps

- No versions are recorded for Coiled's study. The Dask/Spark/DuckDB/Polars versions would have to be pulled from the
  repo's CI requirement files, which were not opened.

## Which comparisons run Spark on a real multi-node cluster vs local mode?

### Takeaway

A real multi-node Spark cluster appears only in Coiled (16 to 320 workers), Polars' PySpark post (distributed,
configuration unstated), Data Minded (a driver plus 1-2 executors on Kubernetes) and Sail (Sail-only cluster runs).
Every other study runs Spark in local mode or on a single node, which is the configuration Spark is weakest in.

### Cited Findings

- Coiled: Spark ran on cloud clusters of 16 x m6i.large (100 GB), 32 x m6i.xlarge (1 TB, 10 TB) and 320 x m6i.xlarge,
  and in local mode on a 16 GB laptop — [Coiled](https://docs.coiled.io/blog/tpch)
- Polars vs PySpark: "Polars is ~3.2x faster than PySpark on a distributed cluster". The Spark node count and instance
  types are not given — [pola.rs](https://pola.rs/posts/polars-pyspark-benchmarks/)
- Data Minded: Spark 3.2.1 on Kubernetes, local and with 1 or 2 executors on m6.2xlarge nodes —
  [Medium](https://medium.com/datamindedbe/use-dbt-and-duckdb-instead-of-spark-in-data-pipelines-9063a31ea2b5)
- Polars PDS-H 2025: one c7a.24xlarge, so all on one machine. Spark mode not stated —
  [pola.rs](https://pola.rs/posts/benchmarks/)
- 650GB post: Spark on a "Databricks Single Node Cluster" with 4 CPUs, against 16 CPUs for the others —
  [Substack](https://dataengineeringcentral.substack.com/p/650gb-of-data-delta-lake-on-s3-polars)
- Iceberg post: Spark "in local mode". The author concedes: "Its unfair as Spark SQL was run in local mode and not a
  cluster mode" —
  [Medium](https://medium.com/@HumanDimension2DataEngineering/duckdb-vs-spark-on-iceberg-1-billion-nyc-taxi-rides-84d143399a25)
- Sail: Spark ran only single-machine (one r8g.4xlarge). The cluster runs were Sail-only —
  [Sail docs](https://docs.lakesail.com/sail/main/introduction/benchmark-results/)
- MotherDuck: a local `make pyspark` run on about 1 GB —
  [MotherDuck](https://motherduck.com/blog/making-pyspark-code-faster-with-duckdb.md)

### Inferences

- The common "DuckDB is 10-100x faster than Spark" result is almost always DuckDB against Spark local mode on one box.
  The cluster results that do exist (Coiled, Polars June 2026) show a gap of about 2-5x instead, or Spark ahead at large
  scale with much more hardware (Coiled).

### Gaps

- No study runs a Spark cluster at equal total cost against single-node DuckDB/Polars at a medium scale like 100 GB-1
  TB, with the Spark configuration published.

## Which test data larger than RAM on one machine, and what happened?

### Takeaway

Several single-machine studies exceed RAM by 3x-60x. DuckDB generally completes and degrades gracefully, with exceptions
on TPC-DS join-heavy queries in 2023. Polars has failed on memory on join-heavy TPC-H (2024), while scan-only tests show
no failures. Spark on a starved single box "performs poorly", and Spark and Polars are described as grinding machines to
a halt. No study sweeps the data/RAM ratio across all four engines.

### Cited Findings

- Coiled: "Spark also performs poorly when given far less memory than the data it has to process". When Polars fails,
  "it tends to fail hard, often resulting in machines grinding to a halt". Spark and Polars "failed ungracefully,
  grinding machines to a halt", while Dask and DuckDB "degraded decently even when not optimally configured". Cloud
  Polars runs above 100 GB were dropped because "initial attempts showed poor scaling behavior" —
  [Coiled](https://docs.coiled.io/blog/tpch)
- Ibis SF-1024 (about 407 GB of Parquet against 96 GiB, about 4x): DuckDB 22/22, DataFusion 17/22, Polars 13/22 with "8
  failing due lack of memory" — [Ibis](https://ibis-project.org/posts/1tbc/)
- DuckDB v1.4 LTS, SF-100,000 on 1.5 TB of RAM: all 22 queries completed, with some spilling about 7 TB —
  [duckdb.org](https://duckdb.org/2025/10/09/benchmark-results-14-lts.html)
- Kuiper et al. (32 GB c6id.4xlarge, TPC-H SF-1000, about 30x RAM): DuckDB's longest query was Q9 at "±241s". HyPer
  "times out after 1,000 seconds for queries 7, 9, 10, and 18", and Umbra "cannot process larger-than-memory
  intermediates". The paper also says: "Only queries 9, 13, and 18 require out-of-core processing for DuckDB, and
  despite spilling to storage, their execution time is not much higher." In the synthetic join sweep, going from 100M to
  200M inner rows took DuckDB "from ±15s to ±51s", HyPer "from ±29s to ±388s" and Umbra "from ±28s to aborting". No
  Spark, Polars or Dask — [PVLDB](https://www.vldb.org/pvldb/vol18/p2748-kuiper.pdf)
- Data Minded TPC-DS SF-100 on 32 GB (about 3x): DuckDB 0.7.1 went OOM on Q64, and on q19, q23, q64 and q95 in the repo,
  "even on larger instances". Spark completed q64 in 324.72 s —
  [Medium](https://medium.com/datamindedbe/use-dbt-and-duckdb-instead-of-spark-in-data-pipelines-9063a31ea2b5),
  [repo](https://raw.githubusercontent.com/nclaeys/tpcds-dbt-benchmarks/main/README.md)
- 650 GB on a 32 GB box (one aggregation): DuckDB 16 min, Polars 12 min, no OOMs. A commenter suggests column pruning
  means the working set may have fit —
  [Substack](https://dataengineeringcentral.substack.com/p/650gb-of-data-delta-lake-on-s3-polars)
- codecentric, up to about 2 TB on 32 GB with scan and filter only: both complete. DuckDB peak RSS stayed "below 2.5 GB"
  and Polars reached up to about 23 GB —
  [codecentric](https://codecentric.de/en/knowledge-hub/blog/duckdb-vs-polars-performance-and-memory-with-massive-parquet-data)
- Sail's single-machine TPC-H SF-100 on 128 GB (fits): Spark 4.2.0 still wrote 115 GB of shuffle spill and peaked at 72
  GB — [Sail docs](https://docs.lakesail.com/sail/main/introduction/benchmark-results/)
- DuckDB's docs say spilling covers aggregations with many groups, distinct counts, joins where both sides exceed
  memory, sorting and windows. Beyond that, "an out-of-memory error is reported and the query is canceled" —
  [duckdb.org memory management](https://duckdb.org/2024/07/09/memory-management.html)

### Inferences

- The evidence on Polars' larger-than-RAM behavior with joins is from 2024 (Coiled, Ibis), before the 2025
  streaming-engine rewrite. Current behavior is untested by a third party.
- The DuckDB OOMs in 2023 (v0.7.1) predate the external hash join in Kuiper et al. They show versions matter more than
  engine names.

### Gaps

- No study sweeps data size as a multiple of RAM (for example 0.25x, 0.5x, 1x, 2x, 4x, 8x) on one machine for DuckDB,
  Polars, Dask and Spark together, with joins, reporting time, spill bytes and the failure mode (OOM kill, error or
  thrash).
- No current (2026) third-party larger-than-RAM data exists for Polars' new streaming engine or Spark 4.x local mode.

## Does any compare equal-spend single large node vs several smaller nodes?

### Takeaway

Only partially. Polars (July 2026) compared one m8i.32xlarge against 32 m8i.xlarge at "priced similar" cost, but for
Polars alone. Polars (June 2026) and Coiled matched resources or reported cost ratios without an equal-spend
Spark-vs-DuckDB/Polars test. Appuswamy et al. (2013) is the only rigorous performance-per-dollar comparison, and it
covers Hadoop only. Nobody compares one big server against 4 quarter-size servers across these engines.

### Cited Findings

- Polars July 2026: "Both machines are priced similar on AWS". Distributed was "slightly faster than single node
  overall". Single node won the join-heavy Q8 and Q9 and lost the I/O-bound Q6, Q14 and Q15, partly due to burstable
  per-instance network. The secondary run on a single NUMA node found single node faster "on most queries" —
  [pola.rs](https://pola.rs/posts/single-node-vs-distributed)
- Polars June 2026: the distributed setup has "the same total vCPUs, RAM and storage as single node". It gives no costs
  and no single-vs-distributed comparison — [pola.rs](https://pola.rs/posts/polars-pyspark-benchmarks/)
- Coiled: "Dask and Spark can easily get 5x speed increases over DuckDB at a 10x hardware cost difference". That is a
  cost ratio, not equal spend — [Coiled](https://docs.coiled.io/blog/tpch)
- Appuswamy et al. (SoCC 2013) compared a 32-core server with 512 GB RAM and SSDs, at about $25k, against 8-node and
  16-node clusters at $19k and $38k. "A scale-up server with 32 cores outperforms an 8-node scale-out configuration,
  also with 32 cores, on 9 out of 11 jobs and is within 11% for the other two." Also: "Compared to a 16-node scale-out
  cluster, a scale-up server provides better performance per dollar for all jobs." On TeraSort, "the scale-up machine
  cannot sort significantly more than 100 GB without running out of memory. At 100 GB, scale-up still provides the best
  performance/$, but the 16-node cluster is close at 88% of scale-up." —
  [PDF](https://microsoft.com/en-us/research/wp-content/uploads/2016/02/a20-appuswamy.pdf)
- The HN debate on aggregate cluster bandwidth vs a single node's NVMe and NIC is argued in comments without
  measurements — [hn.svelte.dev](https://hn.svelte.dev/item/45920881)

### Inferences

- The Polars July 2026 result suggests two effects any equal-spend test must control: AWS per-instance network burst
  credits favor many small nodes on short S3-bound runs, and a 2-socket NUMA machine handicaps single-node engines. Run
  length and instance generation can therefore flip the outcome.

### Gaps

- No equal-spend 1 x N vs 4 x N/4 comparison exists that includes DuckDB or Polars on the big node and Spark or Dask on
  the small ones, at medium scales (tens of GB to a few TB).

## What does Coiled's TPC-H study conclude at which scale factors, and on what hardware?

### Takeaway

"No project wins." On a 16 GB laptop at 10-100 GB, DuckDB or Polars wins small and Dask or DuckDB wins big. In the cloud
at 1 TB or less, Dask or DuckDB wins. At 10 TB on clusters, Dask or Spark wins, with Dask about 2x faster than Spark.

### Cited Findings

- Recommendations: "Local + small? Choose DuckDB or Polars"; "Local + big? Choose Dask or DuckDB"; "Cloud at 1 TB or
  less? Choose Dask or DuckDB"; "Cloud at large scale? Choose Dask or Spark" —
  [Coiled](https://docs.coiled.io/blog/tpch)
- "DuckDB and Dask are the most robust choices today." "DuckDB generally does better for smaller datasets. Dask does a
  bit better on larger datasets." Dask was capped at 128 cores for that comparison —
  [Coiled](https://docs.coiled.io/blog/tpch)
- "Spark's days seem to be numbered." The data shows that "Dask is usually faster than Spark, and more robustly
  performant across scales" — [Coiled](https://docs.coiled.io/blog/tpch)
- Hardware: local, an M1 with 8 cores and 16 GB. Cloud single node, m6i.8xlarge (100 GB) and m6i.32xlarge (1 TB, 10 TB).
  Cloud clusters, 16 x m6i.large, 32 x m6i.xlarge and 320 x m6i.xlarge — [Coiled](https://docs.coiled.io/blog/tpch)

### Inferences

- Coiled sells hosted Dask, so its conclusions favor its own product in the same way Polars' and DuckDB's own benchmarks
  do. It is still the only study that runs all four engines on the same queries across 10 GB-10 TB.

### Gaps

- Per-scale runtimes are only in charts, so exact numbers can't be quoted from the text. Engine versions are not stated.

## Gaps no existing comparison covers (summary for the proposed post)

### Takeaway

No published study does (a) or (b). A post that does both, with current versions (DuckDB 1.4/1.5, Polars 1.3x+
streaming, Dask 2025+, Spark 4.x), would be new.

### Cited Findings

- The closest to (a): Coiled (a 16 GB laptop at 10/100 GB, two points only), Ibis (about 4x RAM, three engines without
  Spark or Dask), Kuiper et al. (about 30x RAM, DuckDB, HyPer and Umbra only) and codecentric (up to about 60x RAM, scan
  only, DuckDB and Polars) — [Coiled](https://docs.coiled.io/blog/tpch), [Ibis](https://ibis-project.org/posts/1tbc/),
  [PVLDB](https://www.vldb.org/pvldb/vol18/p2748-kuiper.pdf),
  [codecentric](https://codecentric.de/en/knowledge-hub/blog/duckdb-vs-polars-performance-and-memory-with-massive-parquet-data)
- The closest to (b): Polars July 2026 (Polars only, 1 vs 32 nodes, similar price) and Appuswamy 2013 (Hadoop only,
  performance per dollar) — [pola.rs](https://pola.rs/posts/single-node-vs-distributed),
  [PDF](https://microsoft.com/en-us/research/wp-content/uploads/2016/02/a20-appuswamy.pdf)

### Inferences

- **No four-engine data/RAM sweep.** No study holds the machine fixed and sweeps data from below RAM to several times
  RAM for all four engines with join-heavy queries, recording slowdown curves, spill volume and how each one fails.
- **Spark local vs cluster on the same hardware budget.** Studies run either Spark local mode or a cluster with more
  hardware. None separates the "local-mode penalty" from the "distribution benefit" at equal spend.
- **Equal spend, 1 vs 4 nodes, across engines.** Polars used 1 vs 32 nodes at similar price for Polars alone. Nobody
  tests a moderate split (1 big vs 4 quarter-size) where Spark and Dask clusters face DuckDB and Polars on the big box.
- **Failure mode recorded as data.** Coiled describes failures qualitatively ("grinding machines to a halt"), and others
  report OOM counts. None records the data/RAM ratio at which each engine first fails, or whether it errors, gets
  OOM-killed or thrashes.
- **Confounders to control, from the Polars July 2026 post:** network burst credits on small instances, NUMA on large
  ones and the S3 read path versus local NVMe.

### Gaps

- The dataexpert.io "100x" post was paywalled and could not be checked. Its setup may or may not fill one of these gaps.
- The separate Data Minded post "head-to-head comparison of dbt SQL engines" was not opened.
