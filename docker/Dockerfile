FROM python:3.13-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends openjdk-21-jre-headless procps \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir duckdb==2.0.1 polars==2.2.0 'dask[dataframe]==2026.11.0' distributed==2026.11.0 \
    pyspark==4.3.0 pyarrow==26.0.1 pydantic-settings linetimer
ARG UID=1000
RUN useradd -m -u $UID bench
