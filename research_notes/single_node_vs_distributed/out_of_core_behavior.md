# Out-of-core behavior of DuckDB, Polars, Dask and Spark on a single machine (December 2026)

Latest stable versions found (from each project's GitHub releases/tags, queried 2026-12-08):

| Engine             | Latest stable                                   | Source                                                                                                                                                 |
| ------------------ | ----------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| DuckDB             | v2.0.1 (2026-11-20); 1.5.x line still supported | [GitHub release v2.0.1](https://github.com/duckdb/duckdb/releases/tag/v2.0.1)                                                                          |
| Polars (Python)    | py-2.2.0 (2026-11-24)                           | [GitHub release py-2.2.0](https://github.com/pola-rs/polars/releases/tag/py-2.2.0)                                                                     |
| Dask / distributed | 2026.11.0 (2026-11-23)                          | [dask release](https://github.com/dask/dask/releases/tag/2026.11.0), [distributed release](https://github.com/dask/distributed/releases/tag/2026.11.0) |
| Apache Spark       | v4.3.0 (docs site "latest" = 4.3.0)             | [Spark tuning docs](https://spark.apache.org/docs/latest/tuning.html)                                                                                  |

## DuckDB: memory limit, spilling operators, failure modes, cgroups

### Takeaway

DuckDB 2.0 defaults `memory_limit` to 80% of the smaller of system memory and the cgroup memory limit (v1 or v2), so
under `docker --memory` it sizes itself to the container automatically. GROUP BY, JOIN, ORDER BY and window functions
all spill to `temp_directory`. The limit covers only the buffer manager, though, so some allocations bypass it and the
Linux OOM killer can still kill the process. Holistic aggregates such as `string_agg` and ordered aggregates can't
spill.

### Cited Findings

- `memory_limit`/`max_memory`: "The maximum memory of the system (e.g., 1GB)", default "80% of RAM". `threads`: default
  "# CPU cores". `preserve_insertion_order`: default `true`; "If set to false, then the system is allowed to re-order
  any results that do not contain ORDER BY clauses." `temp_directory`: default "database_name.tmp" or ".tmp" (in
  in-memory mode). `max_temp_directory_size`: default "90% of available disk space". `temp_file_encryption`: default
  `false`. — [DuckDB 2.0 configuration overview](https://duckdb.org/docs/2.0/configuration/overview.html)
- Limits page: memory default "80% of RAM", and "This limit only applies to the buffer manager." Temp storage defaults
  to "90% of available disk space" via `max_temp_directory_size`. —
  [DuckDB 2.0 limits](https://duckdb.org/docs/2.0/operations_manual/limits.html)
- Source (v2.0.1), `DBConfig::SetDefaultMaxMemory`: `options.maximum_memory = memory * 8 / 10;` ("Otherwise, use 80% of
  the available memory"). — [config.cpp @ v2.0.1](https://github.com/duckdb/duckdb/blob/v2.0.1/src/main/config.cpp)
- Source (v2.0.1), `DBConfig::GetSystemAvailableMemory`: on Linux it checks `SLURM_MEM_PER_NODE`/`SLURM_MEM_PER_CPU`
  first, then "Check cgroup memory limit", `return std::min(cgroup_memory_limit_value, available_memory);`. —
  [config.cpp @ v2.0.1](https://github.com/duckdb/duckdb/blob/v2.0.1/src/main/config.cpp)
- Source (v2.0.1), `CGroups::GetMemoryLimit` reads `/sys/fs/cgroup/memory%s/memory.limit_in_bytes` (cgroup v1) and
  `/sys/fs/cgroup%s/memory.max` (cgroup v2), and falls back to the root directory "because in virtual environments the
  cgroups are often mapped to the root directory". —
  [cgroups.cpp @ v2.0.1](https://github.com/duckdb/duckdb/blob/v2.0.1/src/common/cgroups.cpp)
- Source (v2.0.1), default threads: `physical_cores = std::thread::hardware_concurrency()`, then `SLURM_CPUS_ON_NODE`,
  then `CGroups::GetCPULimit(fs, physical_cores)`. `GetCPULimit` reads the CPU quota files `cpu.max` (v2) and
  `cpu.cfs_quota_us`/`cpu.cfs_period_us` (v1). —
  [config.cpp @ v2.0.1](https://github.com/duckdb/duckdb/blob/v2.0.1/src/main/config.cpp),
  [cgroups.cpp @ v2.0.1](https://github.com/duckdb/duckdb/blob/v2.0.1/src/common/cgroups.cpp)
- Out-of-core operators: "Larger-than-memory workloads are supported by spilling to disk." Of GROUP BY, JOIN, ORDER BY
  and window functions: "DuckDB supports larger-than-memory processing for all of these operators." Exceptions: "Some
  aggregate functions, such as string_agg(), do not support offloading to disk." and "Aggregate functions that use
  sorting are holistic, i.e., they need all inputs before the aggregation can start." `preserve_insertion_order=false`
  "allows the system to re-order any results that do not contain ORDER BY clauses, potentially reducing memory usage."
  For importing or exporting much larger than memory data, "an out of memory error may occur"
  (`Out of Memory Error: failed to allocate data of size ...`). Also: "Starting with version 2.0, DuckDB uses
  asynchronous I/O." —
  [DuckDB 2.0 "How to tune workloads"](https://duckdb.org/docs/2.0/guides/performance/how_to_tune_workloads.html)
- OOM causes: "you may still experience out-of-memory errors if you run queries with multiple blocking operators",
  "certain aggregate functions (such as string_agg() or aggregates with an ORDER BY clause)", "or if you have very
  little available memory compared to the dataset size." Example error:
  `Out of Memory Error: failed to pin block of size 256.0 KiB (476.7 MiB/476.8 MiB used)`. Linux OOM reaper output:
  `Killed`. — [DuckDB 2.0 OOM errors guide](https://duckdb.org/docs/2.0/guides/troubleshooting/oom_errors.html)
- July 2024 blog (DuckDB 1.0 era): the default is "80% of the physical RAM of your system". "The buffer manager abides
  by the same memory limit as any intermediate data structures." "Larger-than-memory intermediates are (partially)
  written to disk in the temporary directory when required." Spilling scenarios it lists: aggregation with many unique
  groups, joining two larger-than-memory tables, sorting a larger-than-memory dataset, a complex window over a
  larger-than-memory table. When the limit is exceeded and spilling is impossible, "an out-of-memory error is reported
  and the query is canceled." `max_temp_directory_size` "defaults to `90%` of the remaining disk space on the drive
  where the temporary files are stored." —
  [Memory Management in DuckDB (2024-07-09)](https://duckdb.org/2024/07/09/memory-management)

### Inferences

- With `docker run --memory=X` on cgroup v2, the container sees its own cgroup at `/sys/fs/cgroup/memory.max` (root
  entry `0::/`), which the code path above reads. The default `memory_limit` should therefore come out to about 0.8·X.
  Confirm in the benchmark with `SELECT current_setting('memory_limit');`.
- Because the limit covers only the buffer manager, set `memory_limit` explicitly below 80% of the container limit (the
  OOM guide's prevention advice points that way) and record it. That avoids exit code 137 (`Killed`) at the larger scale
  factors.
- `--cpuset-cpus` restricts affinity, not quota. DuckDB's thread default comes from `hardware_concurrency()` plus quota
  files, and whether libstdc++'s `hardware_concurrency()` honors affinity is not established here. Set `threads`
  explicitly to the cpuset size.
- Expected failure modes as data grows: (1) a clean `Out of Memory Error` when blocking operators can't evict enough,
  (2) a kernel OOM kill (exit 137) from untracked allocations, (3) a temp-directory size error when spill passes
  `max_temp_directory_size` or the disk fills.

### Gaps

- I didn't find the exact error text for hitting `max_temp_directory_size` in a page I read.
- I didn't read which DuckDB allocations bypass the buffer manager (the OOM page I opened didn't list them).
- I didn't check DuckDB GitHub issues for 2.0-specific spilling bugs.

## Polars: in-memory vs streaming engine, out-of-core spill, fallback, distributed

### Takeaway

Polars 2.x changed the picture. The default `engine="auto"` resolves to the streaming engine. Out-of-core (OOC) spilling
to disk is on by default (budget of 80% of RAM, cgroup-aware, 64 GB disk budget) and covers group-by (with shuffles),
sort (2.0), equi-joins (2.2) and windows. Operations the streaming engine doesn't implement still fall back silently to
the in-memory engine. Distributed execution belongs only to the commercial product (Polars Nanook, formerly Polars Cloud
and Polars On-Prem).

### Cited Findings

- `LazyFrame.collect` in py-2.2.0: `engine: EngineType = "auto"`. "`auto`: use the engine set by
  `Config.set_engine_affinity` or the `POLARS_ENGINE_AFFINITY` environment variable, falling back to `"streaming"` if
  unset." Streaming "processes queries in batches, reducing memory pressure and often outperforming the in-memory
  engine." —
  [frame.py @ py-2.2.0](https://github.com/pola-rs/polars/blob/py-2.2.0/py-polars/src/polars/lazyframe/frame.py)
- Streaming user guide: the engine can "execute the query in batches allowing you to process datasets that do not fit in
  memory." Some operations are "inherently non-streaming, or are not implemented in a streaming manner (yet)"; for those
  Polars falls back to the in-memory engine, with no action needed from the user. Inspect with
  `show_graph(plan_stage="physical", engine="streaming")`. The page lists no unsupported operations and doesn't mention
  spilling. — [Polars user guide: Streaming](https://docs.pola.rs/user-guide/concepts/streaming/)
- py-2.0.0 release notes: "Enable OOC by default with 80% of available RAM as threshold (#29741)", "Set default OOC disk
  budget to 64 GB (#29734)", "Add POLARS_OOMKILL_THRESHOLD_MB (#29735)", "Add streaming (out-of-core) sort (#29657)",
  "Fix OOM on TPCH SQL and fix fuzzing errors (#29389)". —
  [Polars py-2.0.0 release](https://github.com/pola-rs/polars/releases/tag/py-2.0.0)
- py-2.1.0 release notes: "Streaming OOC group-by with shuffles (#29911)", "Wait for spills while over the out-of-core
  memory budget (#30294)", "Make file readers wait for spills while over the memory budget (#30296)", "Lower the default
  out-of-core prefetch fraction to 0.5 (#30292)", "Set default spill compression level to 1 (#30237)", "Improve OOC
  out-of-disk error (#29761)". — [Polars py-2.1.0 release](https://github.com/pola-rs/polars/releases/tag/py-2.1.0)
- py-2.2.0 release notes: Highlights "Out-of-core joins (#30679)", "Make the streaming equi-join build side fully
  spillable (#30558)", "Lower the default OOC dirty page limit to 0.8 of total memory (#30838)", "Race condition in
  spill token waiters bit (#31021)". —
  [Polars py-2.2.0 release](https://github.com/pola-rs/polars/releases/tag/py-2.2.0)
- OOC config defaults (py-2.2.0 source): `POLARS_OOC_MEMORY_BUDGET_FRACTION` = 0.8, `POLARS_OOC_MEMORY_BUDGET_MB` =
  unlimited, `POLARS_OOC_DISK_BUDGET_MB` = `64 * 1000` ("64 GB"), `POLARS_OOC_SPILL_COMPRESSION_LEVEL` = 1, spill format
  IPC ("Unused at the moment, always IPC"), `POLARS_OOC_DIRTY_LIMIT_FRACTION` = 0.8, `POLARS_OOMKILL_THRESHOLD_FRACTION`
  = infinity and `POLARS_OOMKILL_THRESHOLD_MB` = unlimited (off by default). Spill dir override: `POLARS_OOC_SPILL_DIR`.
  — [polars-config lib.rs @ py-2.2.0](https://github.com/pola-rs/polars/blob/py-2.2.0/crates/polars-config/src/lib.rs)
- Default spill directory: "Linux: `/var/tmp/polars-{USER}/spill` (always real disk, never tmpfs)". The source comment
  says this exists because `POLARS_TEMP_DIR_BASE_PATH` "uses `std::env::temp_dir()` which may be tmpfs on Linux." —
  [spill_path.rs @ py-2.2.0](https://github.com/pola-rs/polars/blob/py-2.2.0/crates/polars-config/src/spill_path.rs)
- Total memory detection: `POLARS_OVERRIDE_TOTAL_MEMORY_MB` if set, else the minimum of `sys.total_memory()`, sysinfo's
  `cgroup_limits()` and `cgroup::process_cgroup_memory_limit()` (which reads `memory.max` via `/proc/self/mountinfo`,
  including parent cgroups). —
  [polars-config lib.rs @ py-2.2.0](https://github.com/pola-rs/polars/blob/py-2.2.0/crates/polars-config/src/lib.rs),
  [cgroup.rs @ py-2.2.0](https://github.com/pola-rs/polars/blob/py-2.2.0/crates/polars-config/src/cgroup.rs)
- Memory manager behavior: `reserve` "spills until the memory in use plus all reservations fits in the budget, waiting
  for the spills to finish. It stops early, without waiting for other work, when nothing more can be spilled and no
  spill is in progress." —
  [memory_manager.rs @ py-2.2.0](https://github.com/pola-rs/polars/blob/py-2.2.0/crates/polars-ooc/src/memory_manager.rs)
- Out-of-disk error: `ComputeError`: "query aborted: spilled data exceeded the out-of-core disk budget, increase
  POLARS_OOC_DISK_BUDGET_MB". —
  [polars-python utils.rs (main branch)](https://github.com/pola-rs/polars/blob/main/crates/polars-python/src/utils.rs)
- Streaming nodes that reference `SpillFrame` (main branch code search): group_by sink, hash_shuffle, sort, joins
  (merge_join, asof_join, equi-join utils), window, in_memory_sink, multiplexer, reverse, shift, negative_slice. —
  [GitHub code search over pola-rs/polars](https://github.com/pola-rs/polars/tree/main/crates/polars-stream/src/nodes)
- Distributed: "The distributed engine, which the open-source library does not include, spreads one query over many
  workers." "Polars Nanook brings Polars Cloud and Polars On-Prem together in one product" ("Formerly Polars Cloud and
  Polars On-Prem"), with "Developer, Team and Enterprise plans". — [Polars Nanook docs](https://docs.nanook.pola.rs/)

### Inferences

- In a container, Polars 2.2 should size its OOC budget to 0.8 × the cgroup limit with no extra config. The 64 GB
  default disk budget caps spill, which matters at 5-20x RAM with SF in the hundreds, so set `POLARS_OOC_DISK_BUDGET_MB`
  explicitly.
- Spill goes to `/var/tmp`, not `/tmp`. In a Docker container that's the container's writable layer unless a volume is
  mounted there. Mount a volume at the spill dir or set `POLARS_OOC_SPILL_DIR`.
- Expected failure modes: (1) a kernel OOM kill when untracked memory or an in-memory fallback node exceeds the cgroup
  limit, since the built-in OOM-kill threshold is off by default; (2) the `ComputeError` out-of-disk abort. The silent
  fallback to in-memory is the main benchmark risk: check the physical plan with
  `show_graph(plan_stage="physical", engine="streaming")` for each TPC-H query.
- Benchmarks of Polars 1.x (before OOC) aren't comparable to 2.x for larger-than-RAM data. Record the exact version.

### Gaps

- I found no official user-guide page documenting OOC/spill settings. All the setting details come from source and
  release notes, and the env var names may change.
- The spill-capable node list comes from a code search on the main branch, not the py-2.2.0 tag. I didn't confirm which
  TPC-H operators (e.g., non-equi joins, some aggregations) still fall back to in-memory.
- I didn't find whether `POLARS_TEMP_DIR` affects OOC spill (the source suggests a separate setting,
  `POLARS_OOC_SPILL_DIR`).

## Dask: worker memory thresholds, P2P shuffle, spilling, LocalCluster defaults, failure modes

### Takeaway

Each Dask worker has a `memory_limit` (LocalCluster default "auto" splits system memory evenly across workers, and
`memory_limit()` takes cgroup v1/v2 limits into account). The thresholds are target 0.60 (spill managed data), spill
0.70, pause 0.80 and terminate 0.95 (the nanny kills and restarts the worker). Spill goes to the worker's local
directory (default the OS temp dir), with no size cap by default. With a distributed client and pyarrow, shuffles
default to P2P, which stages data on disk and raises `P2POutOfDiskError` when the disk fills.

### Cited Findings

- Thresholds (distributed 2026.11.0 docs): target 0.60, "When the managed memory exceeds 60% of the memory limit", the
  worker spills LRU data to disk. Spill 0.70: process memory above 70% triggers more aggressive spilling until it drops
  below 60%. Pause 0.80: the thread pool stops starting queued tasks and data transfers are throttled. Terminate 0.95:
  the nanny terminates the worker; "Tasks will be cancelled mid-execution and rescheduled elsewhere" and "all unique
  data on the worker will be lost and will need to be recomputed." Spill goes to the OS temp dir (`/tmp` on Linux) by
  default, changed with `--local-directory`. Unmanaged memory (interpreter, task heap, fragmentation, leaks, memory not
  returned by the allocator) counts toward RSS-based decisions. The Nanny sets `MALLOC_TRIM_THRESHOLD_` to `65536` by
  default. — [Dask distributed: Worker Memory Management](https://distributed.dask.org/en/stable/worker-memory.html)
- Config defaults (distributed.yaml @ 2026.11.0): `target: 0.60`, `spill: 0.70`, `pause: 0.80`, `terminate: 0.95`,
  `max-spill: false` ("Max size of the spill file on disk... Set to false for no maximum"), `spill-compression: auto`,
  scheduler `allowed-failures: 3` ("number of retries before a task is considered bad"),
  `p2p: comm: buffer: 1 GiB, concurrency: 10`. —
  [distributed.yaml @ 2026.11.0](https://github.com/dask/distributed/blob/2026.11.0/distributed/distributed.yaml)
- `memory_limit()` "Takes the minimum value" of system memory, cgroup files
  `/sys/fs/cgroup/memory/memory.limit_in_bytes`, `.../memory.soft_limit_in_bytes` (v1), `/sys/fs/cgroup/memory.max`,
  `memory.high`, `memory.low` (v2), and `RLIMIT_RSS`, logging "Setting system memory limit based on cgroup value defined
  in %s". —
  [distributed/system.py @ 2026.11.0](https://github.com/dask/distributed/blob/2026.11.0/distributed/system.py)
- LocalCluster: `memory_limit` default "auto" ("the total system memory is split evenly between the workers"). "the
  limit will only be enforced when `processes=True`, and the limit is only enforced on a best-effort basis — it's still
  possible for workers to exceed this limit." `processes` defaults to True. With no args,
  `n_workers, threads_per_worker = nprocesses_nthreads()`. —
  [distributed/deploy/local.py @ 2026.11.0](https://github.com/dask/distributed/blob/2026.11.0/distributed/deploy/local.py)
- `dask.system.cpu_count()` takes the minimum of host CPUs, CPU affinity (`os.process_cpu_count()` / `sched_getaffinity`
  / psutil) and the cgroup CPU quota. —
  [dask/system.py @ 2026.11.0](https://github.com/dask/dask/blob/2026.11.0/dask/system.py)
- Default shuffle method: config `dataframe.shuffle.method` if set; else `"disk"` with no distributed client; else
  `"p2p"` if pyarrow is available, otherwise `"tasks"`. —
  [dask/utils.py @ 2026.11.0](https://github.com/dask/dask/blob/2026.11.0/dask/utils.py)
- P2P stores shards in a `DiskShardsBuffer` (or `MemoryShardsBuffer` when `disk=False`). On out of disk:
  `P2POutOfDiskError(OSError)`: "P2P ran out of available disk space while temporarily storing transferred data. Please
  make sure that P2P has enough disk space available by increasing the number of workers or the size of the attached
  disk." —
  [shuffle/_core.py @ 2026.11.0](https://github.com/dask/distributed/blob/2026.11.0/distributed/shuffle/_core.py),
  [shuffle/_exceptions.py @ 2026.11.0](https://github.com/dask/distributed/blob/2026.11.0/distributed/shuffle/_exceptions.py)

### Inferences

- Under `docker --memory=X --cpuset-cpus=N`, a default `LocalCluster()` should detect X via cgroup v2 `memory.max` and N
  via affinity, then split X across workers. Per-worker limits can get small (X / n_workers), so unmanaged memory
  triggers pause and terminate early. Fewer workers with more threads usually helps here (judgement).
- Expected failure chain past RAM: spill to `/tmp` → pause (apparent hang or slowness) → nanny terminate at 95% → task
  retried; after `allowed-failures: 3` the scheduler marks the task bad and the client raises `KilledWorker`. If the
  container cgroup kills a worker before the nanny does, it has the same effect.
- Spill has no size cap by default (`max-spill: false`), so a disk-full error is the eventual limit. Mount the local
  directory on a volume.

### Gaps

- The worker-memory page I read doesn't name `KilledWorker`. The link between `allowed-failures` and `KilledWorker`
  comes from the config comment plus general knowledge, not a page I opened.
- I didn't open the P2P shuffle docs page (the URL tried returned 404), so P2P memory limits and known issues are
  undocumented here.

## Spark (4.3.0): memory settings, unified memory, spill, local dirs, AQE, OOM errors, container overhead

### Takeaway

Spark doesn't derive its heap from cgroups: `spark.driver.memory` defaults to `1g`, and in local mode the driver JVM
does all the work, so `--driver-memory` must be set at launch to use the container. Execution memory (shuffles, joins,
sorts, aggregations) is 60% of (heap − 300 MiB), shared with storage, and spills to `spark.local.dir` (default `/tmp`).
Failures show up as `java.lang.OutOfMemoryError` / `SparkOutOfMemoryError`-class errors or as a container OOM kill when
heap plus off-heap plus overhead exceeds `--memory`.

### Cited Findings

- `spark.driver.memory`: default `1g`. "In client mode, this config must not be set through the `SparkConf` directly in
  your application, because the driver JVM has already started at that point. Instead, please set this through the
  `--driver-memory` command line option or in your default properties file." —
  [Spark 4.3.0 configuration](https://spark.apache.org/docs/latest/configuration.html)
- `spark.executor.memory`: default `1g`, "with minimum value `450m`".
  `spark.driver.memoryOverhead`/`spark.executor.memoryOverhead` default to memory × `memoryOverheadFactor` (default
  `0.10`); "This option is currently supported on YARN and Kubernetes." The container maximum for an executor "is
  determined by the sum of `spark.executor.memoryOverhead`, `spark.executor.memory`, `spark.memory.offHeap.size` and
  `spark.executor.pyspark.memory`." —
  [Spark 4.3.0 configuration](https://spark.apache.org/docs/latest/configuration.html)
- `spark.memory.offHeap.enabled`: default `false`. `spark.memory.offHeap.size`: default `0`; "This setting has no impact
  on heap memory usage, so if your executors' total memory consumption must fit within some hard limit then be sure to
  shrink your JVM heap size accordingly." —
  [Spark 4.3.0 configuration](https://spark.apache.org/docs/latest/configuration.html)
- `spark.local.dir`: default `/tmp`; "Directory to use for 'scratch' space in Spark, including map output files and RDDs
  that get stored on disk." "This will be overridden by SPARK_LOCAL_DIRS (Standalone) or LOCAL_DIRS (YARN) environment
  variables set by the cluster manager." `spark.shuffle.spill.compress`: default `true`. `spark.memory.fraction`:
  default `0.6`; "The lower this is, the more frequently spills and cached data eviction occur." —
  [Spark 4.3.0 configuration](https://spark.apache.org/docs/latest/configuration.html)
- Unified memory: "Execution memory refers to that used for computation in shuffles, joins, sorts and aggregations...
  execution and storage share a unified region (M)... Execution may evict storage if necessary... Storage may not evict
  execution." `spark.memory.fraction` is a fraction of "(JVM heap space - 300MiB) (default 0.6)", and "The rest of the
  space (40%) is reserved for user data structures, internal metadata in Spark, and safeguarding against OOM errors".
  `spark.memory.storageFraction` default 0.5. OOM advice: "Sometimes, you will get an OutOfMemoryError not because your
  RDDs don't fit in memory, but because the working set of one of your tasks... was too large... The simplest fix here
  is to increase the level of parallelism". — [Spark 4.3.0 tuning](https://spark.apache.org/docs/latest/tuning.html)
- AQE: `spark.sql.adaptive.enabled` default `true` ("enabled by default since Apache Spark 3.2.0"). Coalesce partitions
  and skew-join handling default `true`. `spark.sql.shuffle.partitions` default `200`.
  `spark.sql.autoBroadcastJoinThreshold` default 10 MB. The page says nothing about spilling. —
  [Spark 4.3.0 SQL performance tuning](https://spark.apache.org/docs/latest/sql-performance-tuning.html)
- Error conditions (v4.3.0 source): `UNABLE_TO_ACQUIRE_MEMORY` "Unable to acquire \<requestedBytes> bytes of memory, got
  \<receivedBytes>." (SQLSTATE 53200); `AGGREGATE_OUT_OF_MEMORY` "No enough memory for aggregation";
  `POINTER_ARRAY_OUT_OF_MEMORY` "Not enough memory to grow pointer array"; `SPILL_OUT_OF_MEMORY` "Error while calling
  spill() on \<consumerToSpill> : \<message>"; `INVALID_DRIVER_MEMORY.SYSTEM_MEMORY` "System memory \<systemMemory> must
  be at least \<minSystemMemory>. Please increase heap size using the --driver-memory option". —
  [error-conditions.json @ v4.3.0](https://github.com/apache/spark/blob/v4.3.0/common/utils/src/main/resources/error/error-conditions.json)

### Inferences

- In `local[N]` mode there are no separate executors. `spark.driver.memory` sets the single JVM's heap (-Xmx), and the
  `memoryOverhead` settings only apply on YARN/Kubernetes. In a Docker container with `--memory=X`, leave room between
  `--driver-memory` and X for metaspace, thread stacks, Netty direct buffers and off-heap. If total RSS exceeds X, the
  kernel kills the JVM (exit 137) rather than Spark raising an error. Judgement: start around 70-75% of X for the heap.
- Sort, sort-merge join, hash aggregation and shuffle spill to `spark.local.dir`, which defaults to `/tmp` inside the
  container, so mount a volume there. With 200 default shuffle partitions and AQE coalescing, per-task working sets at
  5-20x RAM are usually manageable. `UNABLE_TO_ACQUIRE_MEMORY` or `Java heap space` errors point to raising
  `spark.sql.shuffle.partitions`, per the tuning guide's parallelism advice.
- Spark won't pick up the container memory limit on its own because the driver heap is set explicitly from
  `spark.driver.memory` (default 1g). An unconfigured run will under-use memory and spill heavily rather than OOM.

### Gaps

- I didn't open a Spark doc page that describes local-mode memory or JVM container awareness. The local-mode statements
  above are inference.
- I didn't verify the `SPARK_LOCAL_DIRS` env-var docs (that section was truncated in my fetch).
- I didn't check Spark JIRA for 4.x spill or OOM bugs.

## Cross-engine: does each read cgroup limits automatically?

### Takeaway

DuckDB 2.0, Polars 2.2 and Dask 2026.11 all read cgroup memory limits (v1 and v2) and size their defaults from them.
Spark doesn't, because its heap is fixed by `spark.driver.memory` (default 1g). For a fixed-memory benchmark, set every
engine's limit explicitly anyway and log the effective value.

### Cited Findings

- DuckDB: `std::min(cgroup_memory_limit_value, available_memory)` × 0.8. —
  [config.cpp @ v2.0.1](https://github.com/duckdb/duckdb/blob/v2.0.1/src/main/config.cpp)
- Polars: min of system total, sysinfo cgroup limit and process cgroup `memory.max`, with OOC budget fraction 0.8. —
  [polars-config lib.rs @ py-2.2.0](https://github.com/pola-rs/polars/blob/py-2.2.0/crates/polars-config/src/lib.rs)
- Dask: min of system memory, cgroup v1/v2 files and `RLIMIT_RSS`. —
  [distributed/system.py @ 2026.11.0](https://github.com/dask/distributed/blob/2026.11.0/distributed/system.py)
- Spark: `spark.driver.memory` default `1g`, set at JVM launch. —
  [Spark 4.3.0 configuration](https://spark.apache.org/docs/latest/configuration.html)

### Inferences

- Suggested explicit settings per run (judgement): DuckDB `SET memory_limit`, `threads`, `temp_directory`; Polars
  `POLARS_OOC_MEMORY_BUDGET_MB`, `POLARS_OOC_DISK_BUDGET_MB`, `POLARS_OOC_SPILL_DIR`, `POLARS_MAX_THREADS`; Dask
  `LocalCluster(n_workers, threads_per_worker, memory_limit, local_directory)`; Spark `--driver-memory`,
  `spark.local.dir`, `local[N]`. Mount one spill volume for all four so disk capacity is equal.

### Gaps

- I didn't run anything in a container to confirm detected values. That belongs in the benchmark's sanity step.
