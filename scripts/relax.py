"""Write a copy of a generated scale factor with dates as timestamp_s and decimals as
double, file for file, the schema Coiled's Dask queries were written against.

With --delete-source, each original file is deleted once converted, so a disk that holds
one copy is enough.

usage: relax.py SF [--delete-source]
"""

import sys
from pathlib import Path

import duckdb

src = Path(__file__).resolve().parent.parent / "data" / f"sf{sys.argv[1]}"
dst = src.with_name(src.name + "-relaxed")
con = duckdb.connect()
for f in sorted(src.glob("*/*.parquet")):
    cols = []
    for name, typ, *_ in con.execute(f"DESCRIBE SELECT * FROM '{f}'").fetchall():
        if typ == "DATE":
            cols.append(f"{name}::TIMESTAMP_S AS {name}")
        elif typ.startswith("DECIMAL"):
            cols.append(f"{name}::DOUBLE AS {name}")
        else:
            cols.append(name)
    out = dst / f.parent.name / f.name
    out.parent.mkdir(parents=True, exist_ok=True)
    con.execute(
        f"COPY (SELECT {', '.join(cols)} FROM '{f}') TO '{out}' (FORMAT parquet,"
        " COMPRESSION snappy)"
    )
    if "--delete-source" in sys.argv:
        f.unlink()
