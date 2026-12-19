# Scale-out engines and the cost of an equal-spend test on Hetzner Cloud (December 2026)

All pages below were fetched on 2026-12-08. Hetzner prices come from Hetzner's own price feed that powers its product
page (`live_data_prices.json`, referenced by the page's price web component); the HTML of the product page shows the
same EUR figures (server + Primary IPv4).

## 1. Which engines can spread one query across several machines in open-source form?

### Takeaway

Spark (standalone), Dask (distributed), Sail, Daft (on Ray) and DeepSeek's smallpond (DuckDB + Ray Core + 3FS) are open
source and run across machines. Open-source Polars is single-node only; its distributed engine ships only in the
commercial Polars Nanook platform, which was called Polars Cloud until November 2026. Plain DuckDB has no multi-node
execution; smallpond is the open route.

### Cited Findings

- **Spark standalone** (docs version 4.3.0): "You can start a standalone master server by executing:
  `./sbin/start-master.sh` ... Once started, the master will print out a `spark://HOST:PORT` URL for itself, which you
  can use to connect workers to it". Workers: "`./sbin/start-worker.sh <master-spark-URL>`". The master port defaults to
  7077, the master web UI to 8080 and the worker UI to 8081. The standalone page never mentions Docker. —
  [Spark Standalone Mode](https://spark.apache.org/docs/latest/spark-standalone.html)
- **Official Spark Docker image**: "spark Docker Official Image ... Maintained by: Apache Spark". Tags include
  `4.3.0-scala2.13-java21-python3-ubuntu`, `4.3.0-python3`, `latest`, with java17/java25 variants and 4.2.1, 4.1.4,
  4.0.5 and 3.5.10 lines. Architectures are amd64 and arm64v8. The page's example is
  `docker run -it spark:python3 /opt/spark/bin/pyspark`. It points to Kubernetes for cluster runs and gives no
  standalone-cluster recipe. — [Docker Hub: spark](https://hub.docker.com/_/spark)
- **Dask distributed across hosts**: "A dask.distributed network consists of one dask scheduler process and several dask
  worker processes that connect to that scheduler ... launch dask scheduler on one node: `$ dask scheduler` Scheduler
  at: tcp://192.0.0.100:8786 Then, launch dask worker on the rest of the nodes ...
  `$ dask worker tcp://192.0.0.100:8786`". The dashboard "is served on port 8787 by default". Worker options include
  `--nthreads` ("Number of threads per process") and `--nworkers` ("Number of worker processes to launch ... Set to
  'auto' to set nworkers and nthreads dynamically based on CPU_COUNT"). —
  [Dask: Command Line deployment](https://docs.dask.org/en/stable/deploying-cli.html)
- Dask client connection: `client = Client('127.0.0.1:8786')`. —
  [Dask distributed quickstart](https://distributed.dask.org/en/stable/quickstart.html)
- **Polars**: "Running on a single node? Polars is open source Free forever, with no usage limits ... When your data
  outgrows one node, Nanook runs the same code unchanged at scale." Every plan lists "Polars distributed engine, no
  limit on cores or nodes". Plans: Developer is free with "2,000 vCPU-hours/month included" and "Optional pay-as-you-go
  at $0.05 / vCPU-hour"; Team is "$200 / month" with 5,000 vCPU-hours; Enterprise is custom and adds "Air-gapped
  deployment, entirely in your infrastructure". — [Polars Nanook pricing](https://pola.rs/pricing/)
- "Polars Cloud becomes Polars Nanook as the platform matures beyond cloud managed compute to a full data platform for
  both cloud and on-premises (airgapped) environments" (Nov 5, 2026). The same post: "for large scale queries clients
  still fell back to PySpark or a home-grown partitioning setup. We built on-premises to support these questions". —
  [Polars blog](https://pola.rs/posts/polars-cloud-becomes-polars-nanook/)
- `docs.pola.rs/polars-cloud/` now redirects to `docs.nanook.pola.rs/polars-cloud/`, which is a JS redirect page with no
  readable content. — [docs.pola.rs/polars-cloud](https://docs.pola.rs/polars-cloud/)
- **smallpond (DeepSeek)**: "A lightweight data processing framework built on DuckDB and 3FS", MIT license. GraySort: "a
  cluster comprising 50 compute nodes and 25 storage nodes running 3FS. The benchmark sorted 110.5TiB of data in 30
  minutes and 14 seconds, achieving an average throughput of 3.66TiB/min." —
  [smallpond README](https://github.com/deepseek-ai/smallpond)
- "Smallpond uses Ray Core as the task scheduler." —
  [smallpond getting started](https://raw.githubusercontent.com/deepseek-ai/smallpond/main/docs/source/getstarted.rst)
- **Sail (LakeSail)**: "a drop-in Apache Spark replacement written in Rust ... on a distributed, multimodal compute
  engine. Compatible with the Spark Connect protocol", Apache-2.0. Cluster mode is documented for Kubernetes: "You can
  deploy Sail on Kubernetes and run Sail in cluster mode for distributed processing." —
  [lakehq/sail](https://github.com/lakehq/sail)
- **Daft**: Apache-2.0, "Start local, scale to distributed clusters on Ray, Kubernetes". —
  [Eventual-Inc/Daft](https://github.com/Eventual-Inc/Daft)

### Inferences

- For a self-hosted test on Hetzner VMs without Kubernetes, the plain-process options are Spark standalone (the official
  image runs `start-master`/`start-worker`, or `spark-class` in the foreground) and Dask CLI. smallpond and Daft need a
  Ray cluster. Sail documents only Kubernetes for cluster mode.
- A distributed Polars arm would mean the paid/free-tier Nanook platform, not open-source Polars, so it is not like for
  like with the other open engines.

### Gaps

- MotherDuck: no page read that states how its hybrid execution works, so MotherDuck isn't cited. It is a managed
  service either way and doesn't run open-source DuckDB across your own nodes.
- I found no first-party DuckDB extension that runs one query across several machines.
- The Nanook license terms for the distributed engine (beyond "free tier with metered vCPU-hours" and on-premises being
  an Enterprise feature) weren't found.
- No official doc page for a Docker standalone-cluster recipe. The spark-docker `OVERVIEW.md` only documents
  `entrypoint.sh` env vars.

## 2. Theory: why scale-out wins or loses

### Takeaway

The COST metric is the primary-source framing: a distributed system first has to beat a competent single thread (or
here, a single big node) before its scaling counts. On Hetzner, the private network rides on hosts with 2x10 Gb/s
uplinks shared by all VMs. Hetzner publishes no per-VM private-network bandwidth, so the shuffle budget has to be
measured.

### Cited Findings

- "We offer a new metric for big data platforms, COST, or the Configuration that Outperforms a Single Thread. The COST
  of a given platform for a given problem is the hardware configuration required before the platform outperforms a
  competent single-threaded implementation. COST weighs a system's scalability against the overheads introduced by the
  system, and indicates the actual performance gains of the system, without rewarding systems that bring substantial but
  parallelizable overheads." Survey result: "many systems have either a surprisingly large COST, often hundreds of
  cores, or simply underperform one thread for all of their reported configurations." —
  [McSherry, Isard, Murray, HotOS 2015](https://www.usenix.org/conference/hotos15/workshop-program/presentation/mcsherry)
- Hetzner VM hosts: "Most hosts are using two 10 Gb/s uplink interface, which are bundled into a link aggregation group
  (LAG) or bond on Linux using LACP". —
  [Hetzner blog: cloud network stack](https://www.hetzner.com/blog/the-hetzner-cloud-network-stack-history-and-technical-overview/)
- Private network MTU is 1450 bytes against 1500 bytes on the public interface. —
  [Hetzner Networks architecture](https://docs.hetzner.com/networking/networks/technical-concepts/architecture/)
- "The traffic on the private network interfaces is free". "Traffic between cloud servers inside a Network is private
  and isolated, but not automatically encrypted." —
  [Hetzner Networks FAQ](https://docs.hetzner.com/networking/networks/faq/)
- CCX: "one vCPU equals one thread of a physical CPU core ... They run on high-performance hardware and come with a
  generous allocation of I/O and network power." —
  [Hetzner Cloud server FAQ](https://docs.hetzner.com/cloud/servers/faq/)

### Inferences (my reasoning, not sourced)

- **Where scale-out wins:** N nodes bring N times the local NVMe, memory bandwidth and memory capacity. A scan- or
  memory-bound query that is embarrassingly parallel (filter and partial aggregate per partition) gains near-linearly,
  and spilling stops once the working set fits in the summed RAM.
- **Where it loses:** joins and group-bys on non-co-partitioned keys must shuffle about (N-1)/N of the data over the
  network. At 10 Gb/s (about 1.25 GB/s best case, the shared host uplink and not a per-VM guarantee), a shuffle of tens
  of GB costs tens of seconds, while a single node moves the same bytes through memory at tens of GB/s. Add
  scheduler/driver round trips, serialization (JVM for Spark, pickling for Dask), stragglers and the slowest-node
  barrier at each stage.
- **COST applied here:** the fair baseline for "4 small nodes" is "1 node of the same total price" running the best
  single-node engine (DuckDB/Polars), not the same distributed engine on one node.

### Gaps

- Hetzner documents no private-network or per-VM bandwidth figure for CCX. The only number found is the 2x10 Gb/s host
  uplink. Measure it with iperf3 between the actual test servers.
- Hetzner publishes no local NVMe throughput or IOPS figure for CCX.

## 3. Hetzner Cloud CCX: specs, prices, billing, limits, and is 1 big = 4 small?

### Takeaway

CCX sizes run from 2 to 48 dedicated vCPUs at 4 GB RAM per vCPU. Prices are uniform per vCPU only from CCX33 up. CCX13
and CCX23 cost about 24% more per vCPU, so 4x CCX33 costs about 4% more than one CCX53 (same 32 vCPU/128 GB), and 3x
CCX43 costs about 3% less than one CCX63 (same 48 vCPU/192 GB). Billing is hourly with every started hour rounded up, so
a few-hour test costs a few euros. Helsinki (HEL1) has been about 15% cheaper since November 10, 2026.

### Cited Findings: specs (vCPU / RAM / local NVMe)

From the [Hetzner General Purpose (dedicated vCPU) page](https://www.hetzner.com/cloud/general-purpose):

| Type  | vCPU (AMD) | RAM    | NVMe disk |
| ----- | ---------- | ------ | --------- |
| CCX13 | 2          | 8 GB   | 80 GB     |
| CCX23 | 4          | 16 GB  | 160 GB    |
| CCX33 | 8          | 32 GB  | 240 GB    |
| CCX43 | 16         | 64 GB  | 360 GB    |
| CCX53 | 32         | 128 GB | 600 GB    |
| CCX63 | 48         | 192 GB | 960 GB    |

### Cited Findings: current prices (server only, excl. VAT, excl. Primary IPv4)

Source: the [Hetzner price feed](https://www.hetzner.com/_resources/app/data/app/live_data_prices.json) used by the
[General Purpose page](https://www.hetzner.com/cloud/general-purpose). Product keys: CCX13=CLOUD_147 ...
CCX63=CLOUD_152. A Primary IPv4 is CLOUD_21: EUR 0.50/mo (0.0008/h), USD 0.60/mo (0.0010/h). The page's displayed "from"
price is server + IPv4 in HEL1, e.g. CCX13 "€ 36.99 per month ... € 0.0593 per hour".

| Type  | HEL1 EUR/h | HEL1 EUR/mo | HEL1 USD/h | HEL1 USD/mo | FSN1/NBG1 EUR/h | FSN1/NBG1 EUR/mo | FSN1/NBG1 USD/mo | ASH/HIL EUR/h | ASH/HIL USD/h | ASH/HIL USD/mo | SIN EUR/mo |
| ----- | ---------- | ----------- | ---------- | ----------- | --------------- | ---------------- | ---------------- | ------------- | ------------- | -------------- | ---------- |
| CCX13 | 0.0585     | 36.49       | 0.0681     | 42.49       | 0.0689          | 42.99            | 50.49            | 0.0697        | 0.0817        | 50.99          | 53.99      |
| CCX23 | 0.1170     | 72.99       | 0.1378     | 85.99       | 0.1378          | 85.99            | 101.49           | 0.1402        | 0.1650        | 102.99         | 108.49     |
| CCX33 | 0.1883     | 117.49      | 0.2219     | 138.49      | 0.2219          | 138.49           | 162.99           | 0.2259        | 0.2660        | 165.99         | 174.49     |
| CCX43 | 0.3758     | 234.49      | 0.4431     | 276.49      | 0.4423          | 275.99           | 325.49           | 0.4479        | 0.5280        | 329.49         | 340.99     |
| CCX53 | 0.7259     | 452.99      | 0.8574     | 534.99      | 0.8550          | 533.49           | 629.49           | 0.8630        | 1.0184        | 635.49         | 651.99     |
| CCX63 | 1.1618     | 724.99      | 1.3710     | 855.49      | 1.3678          | 853.49           | 1006.99          | 1.3782        | 1.6258        | 1014.49        | 1036.49    |

- Included traffic (EU): "Cloud servers located in the EU include at least 20 TB of included traffic." US: "at least 1
  TB". AP: "at least 0.5 TB". Shown per type, e.g. CCX23 at 20 TB EU / 2 TB US / 2 TB SIN, and CCX43 at 30 TB in NBG1. —
  [General Purpose page](https://www.hetzner.com/cloud/general-purpose)
- Each product block on the page's HTML contains the text "This product is currently unavailable. Please check back
  later." — [General Purpose page](https://www.hetzner.com/cloud/general-purpose). It appears for every CCX size and may
  be a template state toggled by JS. The price feed marks every location `active: true`.

### Cited Findings: 2026 price adjustments

- April 1, 2026: "our price changes will affect both existing products and new orders and will take effect starting on 1
  April 2026." (statement dated February 23, 2026) —
  [Hetzner statement on price adjustment](https://www.hetzner.com/pressroom/statement-price-adjustment/)
- June 15, 2026: "adjust our prices for certain product lines for new orders effective today, 15 June 2026, 8:00 am
  (CEST)". "Existing server contracts will keep their terms and conditions and remain active. The changes apply
  exclusively to new orders and rescales of existing servers". "All dedicated servers and cloud plans at all locations
  are affected by this adjustment." —
  [Hetzner pressroom: standardization and price adjustment](https://www.hetzner.com/pressroom/standardization-and-price-adjustment-of-our-server-products/)
- November 10, 2026: "we are reducing prices for cloud servers at our Helsinki (HEL1) location by 15 percent for new
  orders and rescales", covering "Regular Performance (CPX)" and "General Purpose (CCX)". "The new prices are valid
  until further notice." —
  [Hetzner: Helsinki 15 percent cheaper](https://www.hetzner.com/pressroom/price-reduction-cloud-servers-in-helsinki-now-15-percent-cheaper/)
- Rescaling or restoring a deleted server moves a legacy-priced server to current pricing. —
  [Hetzner Cloud billing FAQ](https://docs.hetzner.com/cloud/billing/faq/)
- The suggested `docs.hetzner.com/general/infrastructure-and-availability/price-adjustment/` returns HTTP 404 (browser
  User-Agent too), so pre/post tables from it could not be read.

### Cited Findings: billing

- "Servers have both a monthly price cap and a price per hour. Your server's bill will never exceed its monthly price
  cap ... we will bill you for the minimum amount, whether that is the monthly price cap OR the hourly price multiplied
  by the number of hours you used the server. We always round up the hourly usage of a server. If you create a server
  just for a few minutes, we will still bill you for one whole hour." "Even if you aren't actively using your server, we
  will bill you for it." — [Hetzner Cloud billing FAQ](https://docs.hetzner.com/cloud/billing/faq/)
- Cost alerts "are a convenience feature rather than a spending limit". —
  [Hetzner Cloud billing FAQ](https://docs.hetzner.com/cloud/billing/faq/)
- "Cloud servers without a Primary IPv4 cost less than before" (IPv4 billed separately). —
  [Hetzner Cloud billing FAQ](https://docs.hetzner.com/cloud/billing/faq/)

### Cited Findings: networks and account limits

- Networks: "Up to 100 attached resources (servers & Load Balancers) per Network", "Up to 3 networks per server"; "We do
  not charge for our Cloud Networks." —
  [Hetzner Networks overview](https://docs.hetzner.com/networking/networks/overview/)
- eu-central zone = Falkenstein (fsn1), Helsinki (hel1), Nuremberg (nbg1). —
  [Hetzner Networks FAQ](https://docs.hetzner.com/networking/networks/faq/)
- "Each customer has a default limit for the number of cloud resources that we simultaneously provide. If this limit is
  reached, no new resources can be created ... navigate to your limits overview and select Request change → Limit
  increase ... this is only possible if you have been with us for a month and paid your first invoice." —
  [Hetzner Cloud server FAQ](https://docs.hetzner.com/cloud/servers/faq/)
- "Please check the Limits page in the Hetzner Console to view the additional current limits". —
  [Hetzner Cloud servers overview](https://docs.hetzner.com/cloud/servers/overview/)

### Cited Findings: hcloud CLI

- API token: Console → project → "Security" → "API tokens" → "Generate API token". "If you select Read & Write, the
  token will be allowed to perform GET, DELETE, PUT and POST requests." "it is not possible to view the token again once
  the window has been closed." —
  [Hetzner: Generating an API token](https://docs.hetzner.com/cloud/api/getting-started/generating-api-token/)
- "The hcloud CLI uses contexts to manage multiple Hetzner Cloud tokens"; `hcloud context create <context-name>` prompts
  for the token. It can also run in Docker with `-e HCLOUD_TOKEN="<your token>"`. —
  [hcloud setup tutorial](https://raw.githubusercontent.com/hetznercloud/cli/main/docs/tutorials/setup-hcloud-cli.md)
- `hcloud server delete <server>...` takes multiple servers. Default config is `~/.config/hcloud/cli.toml`. —
  [hcloud server delete reference](https://raw.githubusercontent.com/hetznercloud/cli/main/docs/reference/manual/hcloud_server_delete.md)

### Inferences: is 1 at size N the same price as k at size N/k? (computed from the table above)

| Pair (equal vCPU and RAM)                                 | HEL1 EUR/h big vs small set | Small-set premium                        |
| --------------------------------------------------------- | --------------------------- | ---------------------------------------- |
| CCX53 (32 vCPU/128 GB/600 GB) vs 4x CCX33 (32/128/960 GB) | 0.7259 vs 0.7532            | +3.8% (USD +3.5%; NBG1 +3.8%; ASH +4.7%) |
| CCX63 (48/192/960 GB) vs 3x CCX43 (48/192/1080 GB)        | 1.1618 vs 1.1274            | -3.0% (all three regions about -3%)      |
| CCX43 (16/64) vs 4x CCX23 (16/64)                         | 0.3758 vs 0.4680            | +24.5%                                   |
| CCX33 (8/32) vs 4x CCX13 (8/32)                           | 0.1883 vs 0.2340            | +24.3%                                   |

- The task's examples don't match vCPU: 4x CCX23 is 16 vCPU (vs CCX53's 32) and 4x CCX33 is 32 vCPU (vs CCX63's 48).
  Equal-spend at those pairings gives the small set about 35% less money and half or two thirds of the cores.
- Per-vCPU-hour EUR in HEL1: CCX13/23 0.0293, CCX33 0.0235, CCX43 0.0235, CCX53 0.0227, CCX63 0.0242. The cleanest
  equal-spend pairs are CCX53 vs 4x CCX33 (4% gap) and CCX63 vs 3x CCX43 (3% gap). The small sets also get more total
  NVMe (960 vs 600 GB; 1080 vs 960 GB).
- Add EUR 0.0008/h per server if each keeps a Primary IPv4. One IPv4 on a jump host plus private-network-only workers
  keeps the comparison equal.
- Test-cost example: 3 hours of CCX53 + 3 hours of 4x CCX33 in HEL1 is about 3 x (0.7259 + 0.7532) = EUR 4.44 before
  VAT, plus partial hours rounded up.

### Gaps

- No official Hetzner figure for private-network throughput between CCX servers or for NVMe throughput. Measure with
  iperf3 and fio.
- The default resource and server limit for a new account isn't published in the docs read (only "a default limit",
  viewable in the Console). Raising it requires one month of tenure plus a paid invoice, so a new account may be unable
  to create 4 large CCX at once.
- hcloud has no single "delete everything" command in the pages read. Teardown is per resource type
  (`hcloud server delete`, and likewise network, volume, primary-ip, ssh-key). Only server delete was read. Deleting the
  whole project in the Console is the other route, but no Hetzner page read confirms that it removes all resources.
- Pre-June/pre-April CCX price tables couldn't be read because Hetzner's price-adjustment doc page 404s. Third-party
  summaries (heise, Tom's Hardware) were not used.
