# Largest single machines on AWS, Azure and Google Cloud (December 2026): the ceiling for "one node"

How the numbers were collected (all on 2026-12-08):

- **AWS prices** come from the public price map AWS uses for its On-Demand pricing page:
  `https://b0.p.awsstatic.com/pricing/2.0/meteredUnitMaps/ec2/USD/current/ec2-ondemand-without-sec-sel/US%20East%20(N.%20Virginia)/Linux/index.json`.
  It is gzip-compressed JSON, and its manifest shows `hawkFilePublicationDate: 2026-12-07T19:42:34Z`. The figures are
  Linux, shared tenancy, us-east-1. The same file also gives vCPU, memory, storage and network for each type. Below it
  is cited as [AWS price map].
- **Azure prices** come from the Azure Retail Prices API, `https://prices.azure.com/api/retail/prices`, filtered to
  `serviceName eq 'Virtual Machines' and armRegionName eq 'eastus' and priceType eq 'Consumption'`, with Windows, Spot
  and Low Priority rows dropped. The figures are Linux pay-as-you-go in East US. Below it is cited as [Azure Retail
  API].
- **GCP prices** come from the static HTML tables on
  `cloud.google.com/products/compute/pricing/{memory-optimized,storage-optimized,general-purpose}`. Those pages render
  one region in their tables, and the region selector's pre-selected option (`aria-selected="true"`) is "Iowa
  (us-central1)". That makes the figures us-central1 on-demand ("Default") prices. Treat this as my reading of the page
  markup, not a label printed next to each table.
- **Price per TiB of RAM per hour** is my own arithmetic: hourly price ÷ (memory in GiB / 1024).

## Q1. What is the largest single instance per provider, what does it cost, and is it on demand or only reserved/by request?

### Takeaway

All three providers top out at about 32 TB of RAM on Intel Sapphire Rapids machines:

| Provider | Largest machine                           | vCPUs       | RAM               |
| -------- | ----------------------------------------- | ----------- | ----------------- |
| AWS      | u7inh-32tb.480xlarge                      | 1,920       | 32 TiB            |
| Azure    | Standard_M1792ixds_32_v3 / M896ixds_32_v3 | 1,792 / 896 | 30,400 GiB        |
| GCP      | x4-1920-32t-metal                         | 1,920       | 32 TB (32,768 GB) |

Prices and purchase terms differ:

- **AWS:** the public On-Demand price list includes u7in-32tb.224xlarge (896 vCPU, 32 TiB) at **$360.99/h**. The
  1,920-vCPU u7inh has no On-Demand price.
- **Azure:** the M896ixds_32_v3 lists at **$410.40/h** pay-as-you-go in East US. The 1,792-vCPU variant has no retail
  price in any region.
- **GCP:** X4 is sold only through the account team, with no public price.

### Cited Findings

#### AWS

- U7i family on the AWS product page:

  | Size                 | vCPU  | Memory (GiB) | Network (Gbps) | EBS (Gbps) |
  | -------------------- | ----- | ------------ | -------------- | ---------- |
  | u7i-6tb.112xlarge    | 448   | 6,144        | 100            | 100        |
  | u7i-8tb.112xlarge    | 448   | 8,192        | 100            | 100        |
  | u7i-12tb.224xlarge   | 896   | 12,288       | 100            | 100        |
  | u7in-16tb.224xlarge  | 896   | 16,384       | 200            | 100        |
  | u7in-24tb.224xlarge  | 896   | 24,576       | 200            | 100        |
  | u7in-32tb.224xlarge  | 896   | 32,768       | 200            | 100        |
  | u7inh-32tb.480xlarge | 1,920 | 32,768       | 200            | 160        |

  All are EBS-only. The page says "Amazon EC2 U7i instances offer up to 32 TiB of memory in a single instance", and its
  only purchase guidance is "reach out your AWS account team or contact us here." —
  [AWS U7i](https://aws.amazon.com/ec2/instance-types/u7i/)

- The EC2 instance-type docs describe u7inh-32tb.480xlarge as 1,920 vCPU, 32,768 GiB, Intel Xeon Sapphire Rapids (960
  cores, 2 threads/core), Linux only. U7i/U7in/U7inh support Dedicated Hosts but not Spot, and the U7i/U7in rows list no
  metal sizes. — [AWS EC2 docs, memory optimized](https://docs.aws.amazon.com/ec2/latest/instancetypes/mo.html)
- The same docs say: "The U-9tb1, U-12tb1, U-18tb1, and U-24tb1 instance types are no longer available for new instance
  launches. If your workload requires a high-memory instance, we recommend that you use a U7i instance type instead." —
  [AWS EC2 docs](https://docs.aws.amazon.com/ec2/latest/instancetypes/mo.html)
- The High Memory page says "EC2 U-1 High Memory instances (9/12/18/24TB) sales ended on 6/20/25". The U-1 sizes still
  offered top out at u-6tb1 (448 logical processors, 6,144 GiB). —
  [AWS High Memory](https://aws.amazon.com/ec2/instance-types/high-memory/)
- On-Demand Linux prices in us-east-1 from the [AWS price map]:

  | Instance             | Price/h    | Notes                                       |
  | -------------------- | ---------- | ------------------------------------------- |
  | u7in-32tb.224xlarge  | $360.98695 | 896 vCPU, 32,768 GiB, EBS only, 200 Gigabit |
  | u7in-24tb.224xlarge  | $270.73128 |                                             |
  | u7in-16tb.224xlarge  | $180.47558 |                                             |
  | u7i-12tb.224xlarge   | $125.58182 |                                             |
  | u7i-8tb.112xlarge    | $83.72     |                                             |
  | u7i-6tb.112xlarge    | $62.79     |                                             |
  | u-6tb1.112xlarge     | $54.60     |                                             |
  | u7inh-32tb.480xlarge | none       | no entry in the On-Demand price map         |

- The largest instances by vCPU in the On-Demand price map are the 896-vCPU u7i/u7in 224xlarge sizes. The next tier is
  448 vCPU (u7i 112xlarge), then 384 vCPU (x8i/r8i/m8i/c8i 96xlarge and metal-96xl). — [AWS price map]

#### Azure

- Mdsv3 Very High Memory sizes:

  | Size                     | vCPUs | Memory (GiB) |
  | ------------------------ | ----- | ------------ |
  | Standard_M896ixds_32_v3  | 896   | 30,400       |
  | Standard_M896ixds_24_v3  | 896   | 23,088       |
  | Standard_M1792ixds_32_v3 | 1,792 | 30,400       |

  All three have a 4,096 GiB temp (local NVMe) disk, 185,000 Mbps network and 8,000 MBps remote storage. The processor
  is an Intel Xeon Platinum 8490H (Sapphire Rapids). —
  [Azure Mdsv3 VHM](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/memory-optimized/mdsv3-vhm-series)

- The same page says: "VHM VM Sizes are virtual machine sizes that are Isolated to a specific hardware type and
  dedicated to a single customer." It also says "The Standard_M1792ixds_32_v3 VM has Simultaneous Multithreading (SMT)
  enabled and is ideal for analytical workloads", while the M896 has SMT disabled. —
  [Azure Mdsv3 VHM](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/memory-optimized/mdsv3-vhm-series)
- Pay-as-you-go Linux prices in East US from the [Azure Retail API]:

  | Size                    | Price/h    |
  | ----------------------- | ---------- |
  | Standard_M896ixds_32_v3 | $410.40    |
  | Standard_M896ixds_24_v3 | $311.688   |
  | Standard_M832ids_16_v3  | $172.0488  |
  | Standard_M832is_16_v3   | $163.856   |
  | Standard_M832s_12_v3    | $110.95808 |
  | Standard_M416ms_v2      | $99.15     |

  A query for `armSkuName eq 'Standard_M1792ixds_32_v3'` across all regions returned `Count: 0`.

- Msv3/Mdsv3 High Memory sizes range from 416 to 832 vCPUs and 5,696 to 15,200 GiB, with 40,000–100,000 Mbps network.
  Only the Mdsv3 HM variant has a local disk, 400 GiB. —
  [Azure M family](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/memory-optimized/m-family)

#### Google Cloud

- X4 bare-metal shapes:

  | Machine type      | vCPUs | Memory (GB) |
  | ----------------- | ----- | ----------- |
  | x4-480-6t-metal   | 480   | 6,144       |
  | x4-480-8t-metal   | 480   | 8,192       |
  | x4-960-12t-metal  | 960   | 12,288      |
  | x4-960-16t-metal  | 960   | 16,384      |
  | x4-1440-24t-metal | 1,440 | 24,576      |
  | x4-1920-32t-metal | 1,920 | 32,768      |

  None has local SSD, and default egress is up to 100 Gbps. The page says: "Contact your Google Cloud account manager
  for pricing and ordering information for X4". It also says on-demand pricing is something to "discuss … for testing X4
  instances". — [GCP memory-optimized](https://docs.cloud.google.com/compute/docs/memory-optimized-machines)

- On that page, M2 "is available with on-demand and spot pricing for an evaluation period only", and "Long running usage
  requires purchasing a resource-based commitment". M4 and M3 "support Spot VMs, reservations". —
  [GCP memory-optimized](https://docs.cloud.google.com/compute/docs/memory-optimized-machines)
- On-demand prices in us-central1 from the
  [GCP memory-optimized pricing](https://cloud.google.com/products/compute/pricing/memory-optimized) page:

  | Machine type    | vCPUs | Memory     | Network  | Price/h       |
  | --------------- | ----- | ---------- | -------- | ------------- |
  | m2-ultramem-416 | 416   | 11,776 GiB | n/a      | $84.223872    |
  | m2-hypermem-416 | 416   | 8,832 GiB  | n/a      | $67.2576      |
  | m4-ultramem-224 | 224   | 5,952 GiB  | 100 Gbps | $41.464125836 |
  | m4-megamem-224  | 224   | 2,976 GiB  | n/a      | $17.6946816   |
  | m3-ultramem-128 | 128   | 3,904 GiB  | n/a      | $24.3648      |

  The page has no x4-* price rows.

**Price per TiB of RAM per hour** (my arithmetic, from the prices above)

| Machine              | Price/h | RAM       | $/TiB-h |
| -------------------- | ------- | --------- | ------- |
| AWS u7in-32tb        | $360.99 | 32 TiB    | $11.28  |
| AWS u7i-12tb         | $125.58 | 12 TiB    | $10.47  |
| AWS u7i-6tb          | $62.79  | 6 TiB     | $10.46  |
| AWS x8i.96xlarge     | $48.74  | 6 TiB     | $8.12   |
| AWS x2iedn.32xlarge  | $26.68  | 4 TiB     | $6.67   |
| AWS x8g.48xlarge     | $18.76  | 3 TiB     | $6.25   |
| AWS r8i.96xlarge     | $26.67  | 3 TiB     | $8.89   |
| Azure M896ixds_32_v3 | $410.40 | 29.69 TiB | $13.82  |
| Azure M832is_16_v3   | $163.86 | 14.84 TiB | $11.04  |
| Azure M832s_12_v3    | $110.96 | 11.13 TiB | $9.97   |
| Azure M416ms_v2      | $99.15  | 11.13 TiB | $8.91   |
| GCP m2-ultramem-416  | $84.22  | 11.5 TiB  | $7.32   |
| GCP m4-ultramem-224  | $41.46  | 5.81 TiB  | $7.13   |
| GCP m3-ultramem-128  | $24.36  | 3.81 TiB  | $6.39   |

### Inferences

- RAM costs roughly $6–14 per TiB-hour at every tier. Above about 6 TiB the premium is modest: AWS goes from about
  $8/TiB-h on x8i to about $11/TiB-h on u7in-32tb. The real cost of going big is the absolute hourly rate, around
  $360–410/h at 32 TB, and the purchase friction.
- AWS's marketing page tells buyers to contact their account team, yet the public price list carries On-Demand rates for
  every u7i/u7in size up to 32 TiB. Per-hour billing of the 32 TiB box appears to exist, quota aside. The 1,920-vCPU
  u7inh has no On-Demand price and is effectively by arrangement.
- Azure's 32 TB VM has a public pay-as-you-go price, but it is "isolated … dedicated to a single customer". The
  analytics-oriented M1792 has no public price at all.
- GCP is the only provider whose 32 TB machine has no public price. For GCP, the largest machine with a public on-demand
  price is m2-ultramem-416 at 11.5 TiB, and M2 is billed on-demand only during an evaluation period.

### Gaps

- None of the provider pages I read states whether u7in or Mv3 VHM need a quota or service-limit request before launch.
  AWS only says to contact the account team.
- I found no public price for AWS u7inh-32tb.480xlarge, Azure M1792ixds_32_v3 or GCP X4.
- The GCP region attribution rests on the page's default-selected region, not a per-table label.
- I did not check whether the GCP M4/M3/M2 network figures (100 Gbps on m4-ultramem-224) change with Tier_1 networking.

## Q2. What is the largest machine an ordinary account can launch on demand (quota aside)?

### Takeaway

Counting only machines with a public on-demand price and no "evaluation only", "contact sales" or "isolated" wording:

| Provider | Most RAM                                                                   | Most vCPUs                                                         |
| -------- | -------------------------------------------------------------------------- | ------------------------------------------------------------------ |
| AWS      | x8i.96xlarge / x8i.metal-96xl: 384 vCPU, 6 TiB, $48.74/h                   | 96xlarge sizes at 384 vCPU (c8i, m8i, r8i, x8i)                    |
| Azure    | Msv3/Mdsv3 High Memory, e.g. M832is_16_v3: 832 vCPU, 15,200 GiB, $163.86/h | same, 832 vCPU                                                     |
| GCP      | m4-ultramem-224: 224 vCPU, 5,952 GiB, $41.46/h                             | c4d-highmem-384 (384 vCPU, 3,024 GiB, $23.91/h) or c3d-highmem-360 |

The AWS u7i/u7in sizes (6–32 TiB) also have On-Demand prices, but AWS pairs them with contact-the-account-team wording.
The Azure M832 sizes are also a high-memory SAP-class tier.

### Cited Findings

- **AWS, On-Demand us-east-1** — [AWS price map]

  | Instance                      | vCPU | Memory    | Local storage     | Network         | Price/h   |
  | ----------------------------- | ---- | --------- | ----------------- | --------------- | --------- |
  | x8i.96xlarge / x8i.metal-96xl | 384  | 6,144 GiB | EBS only          | 100,000 Megabit | $48.74438 |
  | x8i.64xlarge                  | 256  | 4,096 GiB | EBS only          | n/a             | $28.01024 |
  | x2iedn.32xlarge / metal       | 128  | 4,096 GiB | 2 x 1900 NVMe SSD | 100 Gigabit     | $26.676   |
  | r8i.96xlarge / metal-96xl     | 384  | 3,072 GiB | EBS only          | n/a             | $26.67264 |
  | r8id.96xlarge                 | 384  | 3,072 GiB | 6 x 3800 NVMe SSD | n/a             | $31.93344 |
  | r8idn.96xlarge                | 384  | 3,072 GiB | 6 x 3800 NVMe SSD | 600 Gigabit     | $45.01824 |
  | x8g.48xlarge                  | 192  | 3,072 GiB | EBS only          | 50 Gigabit      | $18.7584  |
  | x9gd.48xlarge                 | 192  | 3,072 GiB | 3 x 3800 NVMe SSD | n/a             | $26.96448 |
  | m8i.96xlarge                  | 384  | 1,536 GiB | EBS only          | n/a             | $20.32128 |

- The x8i is Intel Xeon Granite Rapids (192 cores, 2 threads/core). The x8g is Graviton4 and the x9g/x9gd are Graviton5,
  each with 192 cores at 1 thread per core. —
  [AWS EC2 docs](https://docs.aws.amazon.com/ec2/latest/instancetypes/mo.html)
- **Azure, pay-as-you-go East US** — [Azure Retail API]

  | Size                   | Price/h   |
  | ---------------------- | --------- |
  | Standard_M832is_16_v3  | $163.856  |
  | Standard_M832ids_16_v3 | $172.0488 |
  | Standard_M624s_12_v3   | $110.6028 |
  | Standard_M416s_12_v3   | $110.58   |

  The Msv3 HM family is "memory ranging from 6TB to 16TB", 416–832 vCPUs, 5,696–15,200 GiB. —
  [Azure M family](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/memory-optimized/m-family)

- **GCP, on-demand us-central1** —
  [GCP general-purpose pricing](https://cloud.google.com/products/compute/pricing/general-purpose)

  | Machine type          | vCPUs | Memory    | Local SSD  | Price/h       |
  | --------------------- | ----- | --------- | ---------- | ------------- |
  | c4d-highmem-384       | 384   | 3,024 GiB | none       | $23.908269252 |
  | c4d-highmem-384-metal | 384   | 3,072 GiB | none       | $24.08842997  |
  | c4d-highmem-384-lssd  | 384   | 3,024 GiB | 12,000 GiB | $26.538406238 |
  | c3d-highmem-360       | 360   | 2,880 GiB | none       | $22.0446      |
  | c4-highmem-288-lssd   | 288   | 2,232 GiB | 18,000 GiB | $22.714021479 |

- GCP M4 instances "support Spot VMs, reservations", with no evaluation-period wording, unlike M2. —
  [GCP memory-optimized](https://docs.cloud.google.com/compute/docs/memory-optimized-machines)

### Inferences

- For a DuckDB-style workload on a normal account, the realistic ceiling is about 3–6 TiB of RAM and 384 vCPUs, for
  about $19–49/h: AWS x8i/r8i/x8g, GCP c4d-highmem-384 or m4-ultramem-224. Going to 12–32 TiB means a high-memory
  SAP-class box at $84–410/h and probably an account-team conversation.
- GCP's c4d-highmem-384 at $23.91/h for 3 TiB and 384 vCPU is the cheapest 384-vCPU/3-TiB on-demand shape found. AWS
  r8i.96xlarge, at $26.67/h for the same vCPU and RAM, is close.

### Gaps

- Default per-region vCPU quotas for new accounts are well below 384 vCPU on all three clouds. I did not look up the
  exact defaults, which the brief excluded with "quota aside".

## Q3. What is the largest local NVMe per instance (for spill)?

### Takeaway

| Provider | Largest local NVMe    | Machine                                                         | Price/h      |
| -------- | --------------------- | --------------------------------------------------------------- | ------------ |
| GCP      | 168,000 GiB           | z4m-highmem-192 (192 vCPU, 1,488 GiB RAM)                       | $39.54       |
| Azure    | 138 TB (9 × 15.36 TB) | Standard_L160iaos_v5 (160 vCPU, 1,040 GiB)                      | $26.82       |
| AWS      | 120 TB                | i7ie.48xlarge, i8ge.48xlarge, i9ge.48xlarge (192 vCPU, 1.5 TiB) | $22.78–26.20 |

None of the 6–32 TB memory giants has substantial local NVMe. AWS u7i and GCP X4 have none, and Azure VHM has a 4 TiB
temp disk. Local SSD capacity and maximum RAM sit on different machine families.

### Cited Findings

- **AWS, us-east-1 On-Demand** — [AWS price map]

  | Instance                   | Local storage      | Price/h  | Notes       |
  | -------------------------- | ------------------ | -------- | ----------- |
  | i7ie.48xlarge / metal-48xl | 16 x 7500 NVMe SSD | $24.9504 |             |
  | i8ge.48xlarge / metal-48xl | 16 x 7500 NVMe SSD | $22.7808 | 300 Gigabit |
  | i9ge.48xlarge / metal-48xl | 8 x 15000 GB NVMe  | $26.1984 |             |
  | i8g.48xlarge               | 12 x 3750 GB       | $16.4736 |             |
  | i7i.48xlarge               | 12 x 3750 NVMe SSD | $18.121  |             |

  All have 192 vCPU and 1,536 GiB. The only larger local stores are d3en HDDs (24 x 14000 HDD).

- **Azure:** Laosv5 offers "720 GB of local NVMe temp disk capacity allocated per vCPU, with up to 138 TB (9x15.36 TB)
  of local temp disk capacity available on the largest size". Standard_L160iaos_v5 has 160 vCPU and 1,040 GiB, a 20.7M
  IOPS / 117,000 MBps sequential-read temp disk, and 200,000 Mbps network. —
  [Azure Laosv5](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/storage-optimized/laosv5-series)
- **Azure prices, East US:** Standard_L160iaos_v5 $26.822/h, Standard_L128aos_v5 $19.507/h, Standard_L160ias_v5
  $17.908/h. — [Azure Retail API]
- **GCP storage-optimized shapes:**

  | Machine type                  | vCPU | Memory   | Local SSD                | Network                 |
  | ----------------------------- | ---- | -------- | ------------------------ | ----------------------- |
  | z4m-highmem-192               | 192  | 1,488 GB | 168,000 GiB Titanium SSD | up to 400 Gbps internal |
  | z4d-highmem-384-standardlssd  | 384  | 3,024 GB | 84,000 GiB               | n/a                     |
  | z3-highmem-192-highlssd-metal | 192  | 1,536 GB | 72,000 GiB               | n/a                     |

  Z4M/Z4D "are available in select zones and regions", and the Z4M "-cd" variants require a reservation first. —
  [GCP storage-optimized](https://docs.cloud.google.com/compute/docs/storage-optimized-machines)

- **GCP prices, us-central1** —
  [GCP storage-optimized pricing](https://cloud.google.com/products/compute/pricing/storage-optimized)

  | Machine type                             | Price/h       |
  | ---------------------------------------- | ------------- |
  | z4m-highmem-192                          | $39.539831671 |
  | z4d-highmem-384-standardlssd             | $51.483116712 |
  | z3-highmem-192-highlssd-metal            | $27.646346959 |
  | z3-highmem-176-standardlssd (36,000 GiB) | $22.054813479 |

- **Local storage on the memory giants:**
  - AWS u7i/u7in/u7inh: "EBS-Only". — [AWS U7i](https://aws.amazon.com/ec2/instance-types/u7i/)
  - GCP X4: "Local SSD: Not available". —
    [GCP memory-optimized](https://docs.cloud.google.com/compute/docs/memory-optimized-machines)
  - Azure M896ixds_32_v3: one 4,096 GiB temp disk. —
    [Azure Mdsv3 VHM](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/memory-optimized/mdsv3-vhm-series)

### Inferences

- The best "RAM plus spill" shapes an ordinary account can rent combine 3 TiB of RAM with 84 TB of SSD (GCP
  z4d-highmem-384-standardlssd, $51.48/h) or 1.5 TiB of RAM with 120 TB of SSD (AWS i8ge.48xlarge, $22.78/h). The
  cheaper AWS i8g.48xlarge has 45 TB of NVMe for $16.47/h, and it is the machine DuckDB Labs used for its SF100,000 run
  (Q4).
- The local-NVMe-heavy shapes cost about $11–27 per TiB of RAM per hour, more than the memory-optimized boxes at $6–8. A
  buyer pays either for RAM or for disk, not both.

### Gaps

- I did not verify whether GCP Z4M/Z4D are GA or preview. The storage-optimized doc page, as fetched, didn't say.

## Q4. Are there published DuckDB or single-node analytics runs on such huge machines?

### Takeaway

The largest published DuckDB Labs run is TPC-H SF100,000 (100 TB of CSV-equivalent data) on one AWS i8g.48xlarge with
1.5 TB of RAM, 192 Graviton4 cores and a 45 TB NVMe RAID-0. It finished all 22 queries with about 7 TB of spill and a
median query time of 1.19 hours. I found no DuckDB-published run on the 6–32 TB memory machines. The NVIDIA Vera post is
an SF1,000 comparison against an AWS m8id.metal-48xl and gives no prices.

### Cited Findings

- **i8g.48xlarge run** ([DuckDB 1.4 LTS benchmark results](https://duckdb.org/2025/10/09/benchmark-results-14-lts)):
  - "We ran the experiment on an i8g.48xlarge EC2 instance … which has 1.5 TB of RAM and 192 CPU cores (AWS Graviton4,
    Arm64)". It has "12 NVMe SSD disks, each 3750 GB in size", combined into "a single 45 TB partition".
  - The data was "the scale factor 100,000 dataset, which is equivalent to 100,000 GB of CSV files". "The final DuckDB
    database was about 27 TB in size (as a single file!)".
  - Some queries spilled "about 7 terabytes of data". The median query runtime was 1.19 hours and the geometric mean
    1.13 hours.
  - The post gives no cost figures.
- **NVIDIA Vera benchmark** ([DuckDB NVIDIA Vera benchmark](https://duckdb.org/2026/10/16/nvidia-vera-benchmark)):
  - The Vera server is dual-socket with 88 cores per socket and 1,536 GB of memory. The benchmark ran on one socket with
    88 threads.
  - The x86 baseline was an AWS m8id.metal-48xl (Xeon 6975P-C, 96 cores / 192 threads, 768 GiB), run with 96 threads.
    Both machines used "a single NVMe SSD with 3+ TB of storage".
  - The workload was derived from TPC-H at SF1,000. Power-test geomeans:

    | Machine | DuckDB 1.5.5 | 2.0.0-alpha |
    | ------- | ------------ | ----------- |
    | Vera    | 1.497 s      | 1.188 s     |
    | Xeon 6  | 2.288 s      | 1.909 s     |

  - The post states: "We did not price the system, so there is no price/performance figure."
- **MotherDuck:** its largest "Giga" instance uses "the better part of an instance with 192 cores and 1.5 TB of RAM",
  and the post adds "We don't usually share the precise hardware specifications". It reports TPC-DS geomeans of 690 ms
  at SF1,000 and 5.6 s at SF10,000. The post carries no calendar date, refers to DuckDB 2.0 as released "last week", and
  doesn't name the cloud instance. This is a vendor blog, not a provider page. —
  [MotherDuck "Bigger ducks"](https://motherduck.com/blog/bigger-ducks/)

### Inferences

- Published DuckDB results stop at about 1.5 TB of RAM. That sits 20× below the 32 TB ceiling all three clouds sell, so
  DuckDB on u7in, Mv3 VHM or X4 is untested in public, at least by the vendors. At 1.5 TB, spilling to fast local NVMe
  already handled a 100 TB-CSV-equivalent TPC-H.
- Rough cost: about 22 queries × about 1.2 h is roughly a day of i8g.48xlarge time at the current $16.47/h. That is a
  few hundred dollars for SF100,000. This is my extrapolation; the post gives no total wall time or cost.

### Gaps

- I found no DuckDB, DuckDB Labs or MotherDuck benchmark on AWS u7i/u7in/x8i/x8g, Azure M-series or GCP X4/M4.
- I did not search for non-DuckDB single-node engines (ClickHouse, Polars, Umbra/CedarDB, SAP HANA) on these 32 TB
  machines.
