"""Print each converted scale factor's size on disk and uncompressed, from the Parquet
footers, in GB and as a multiple of the benchmark container's 14 GiB.

usage: sizes.py
"""

from pathlib import Path

import pyarrow.parquet as pq

LIMIT = 14 * 2**30
for d in sorted(
    Path(__file__).resolve().parent.parent.glob("data/sf*-relaxed"),
    key=lambda p: int(p.name[2:-8]),
):
    disk = raw = 0
    for f in d.glob("*/*.parquet"):
        disk += f.stat().st_size
        meta = pq.ParquetFile(f).metadata
        raw += sum(
            meta.row_group(i).total_byte_size for i in range(meta.num_row_groups)
        )
    print(
        f"{d.name}: {disk / 1e9:.1f} GB on disk ({disk / LIMIT:.2f}x),"
        + f" {raw / 1e9:.1f} GB uncompressed ({raw / LIMIT:.2f}x)"
    )
