"""Compare each engine's result values for one query at scale factor 1, on the converted
data every engine reads, against DuckDB on the original exact-decimal data, column by
column, with a relative tolerance for floating-point sums. Run inside the benchmark
container.

usage: check_answers.py QUERY
"""

import decimal
import importlib
import os
import sys

import numpy as np
import pandas as pd

run = None


def frame(engine):
    run.ENGINE = engine
    if engine == "duckdb":
        con_query = run.duckdb_query()
        captured = con_query.__closure__
        # rerun through the same path but keep the rows
        sql = next(
            c.cell_contents for c in captured if isinstance(c.cell_contents, dict)
        )["sql"]
        con = next(c.cell_contents for c in captured if hasattr(c.cell_contents, "sql"))
        return con.sql(sql).df()
    if engine == "polars":
        import polars as pl

        mod = importlib.import_module(f"queries.polars.q{run.QUERY}")
        return (
            mod.q(
                **{t: pl.scan_parquet(f"{run.DATA}/{t}/*.parquet") for t in run.TABLES}
            )
            .collect()
            .to_pandas()
        )
    if engine == "dask":
        fn = run.dask_query()
        return next(c.cell_contents for c in fn.__closure__).compute()
    if engine == "spark":
        fn = run.spark_query()
        return next(c.cell_contents for c in fn.__closure__)["df"].toPandas()


def normalize(df):
    df = df.reset_index(drop=True)
    out = pd.DataFrame()
    for i, c in enumerate(df.columns):
        col = df[c]
        decimal_objects = (
            col.dtype == object
            and len(col)
            and isinstance(col.iloc[0], decimal.Decimal)
        )
        if (
            pd.api.types.is_numeric_dtype(col)
            or str(col.dtype).startswith("decimal")
            or decimal_objects
        ):
            out[i] = pd.to_numeric(col.astype(float))
        elif pd.api.types.is_datetime64_any_dtype(col) or "date" in str(col.dtype):
            out[i] = pd.to_datetime(col.astype(str)).dt.date.astype(str)
        else:
            out[i] = col.astype(str).str.strip()
    return out


if __name__ == "__main__":
    # run.py reads its arguments at import, and Dask's worker processes re-import this
    # module, so import it only here
    sys.argv = [sys.argv[0], "duckdb", "1", sys.argv[1]]
    sys.path.insert(0, "/bench")
    run = importlib.import_module("run")
    converted = run.DATA
    run.DATA = converted.removesuffix("-relaxed")
    ref = normalize(frame("duckdb"))
    run.DATA = converted
    for engine in ["duckdb", "polars", "dask", "spark"]:
        got = normalize(frame(engine))
        problems = []
        if got.shape != ref.shape:
            problems.append(f"shape {got.shape} vs {ref.shape}")
        else:
            for i in ref.columns:
                a, b = ref[i], got[i]
                if pd.api.types.is_float_dtype(a):
                    if not np.allclose(
                        a.to_numpy(float), b.to_numpy(float), rtol=1e-6, equal_nan=True
                    ):
                        x, y = a.to_numpy(float), b.to_numpy(float)
                        worst = np.max(np.abs(x - y) / np.maximum(np.abs(x), 1e-12))
                        problems.append(
                            f"column {i} values differ, largest relative difference"
                            f" {worst:.2e}"
                        )
                elif not (a.values == b.values).all():
                    problems.append(
                        f"column {i} differs, e.g. {a[a != b].iloc[0]!r} vs"
                        f" {b[a != b].iloc[0]!r}"
                    )
        print(
            f"q{run.QUERY} {engine}:"
            f" {'match' if not problems else '; '.join(problems)}",
            flush=True,
        )
    os._exit(0)
