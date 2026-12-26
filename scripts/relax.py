"""Write a copy of a generated scale factor with dates as timestamp_s and decimals as
double, file for file, the schema Coiled's Dask queries were written against.

With --delete-source, each original file is deleted once converted, so a disk that holds
one copy is enough.

usage: relax.py SF [--delete-source]
"""

import sys
from pathlib import Path
from typing import cast

import duckdb

src = Path(__file__).resolve().parent.parent / "data" / f"sf{sys.argv[1]}"
dst = src.with_name(src.name + "-relaxed")
con = duckdb.connect()
for f in sorted(src.glob("*/*.parquet")):
    cols: list[str] = []
    described = con.execute(f"DESCRIBE SELECT * FROM '{f}'").fetchall()
    for name, typ, *_ in cast(list[tuple[str, ...]], described):
        if typ == "DATE":
            cols.append(f"{name}::TIMESTAMP_S AS {name}")
        elif typ.startswith("DECIMAL"):
            cols.append(f"{name}::DOUBLE AS {name}")
        else:
            cols.append(name)
    out = dst / f.parent.name / f.name
    out.parent.mkdir(parents=True, exist_ok=True)
    _ = con.execute(
        f"COPY (SELECT {', '.join(cols)} FROM '{f}') TO '{out}' (FORMAT parquet,"
        + " COMPRESSION snappy)"
    )
    if "--delete-source" in sys.argv:
        f.unlink()
