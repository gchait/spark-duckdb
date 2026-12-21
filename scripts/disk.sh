#!/bin/bash
# Measure the scratch disk the engines spill to, with fio in a throwaway container
# pinned like the benchmark runs, and write the summary to results/disk.txt.
cd "$(dirname "${0}")/.." || exit 1
set -e
mkdir -p data/disktest
docker build -q -t sdbench-fio - > /dev/null << 'DOCKERFILE'
FROM debian:trixie-slim
RUN apt-get update -qq && apt-get install -y -qq fio && rm -rf /var/lib/apt/lists/*
DOCKERFILE
run() {
  echo "== ${1}"
  docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 0-7 \
    -v "${PWD}/data/disktest:/t" -w /t sdbench-fio \
    fio --name=t --directory=/t --group_reporting --end_fsync=1 "${@:2}" | grep \
    -E '^\s+(WRITE|READ):'
  rm -f data/disktest/*
}
{
  run "sequential write, 1 job, 1 MiB blocks, 8 GiB" --rw=write --bs=1M --size=8g \
    --numjobs=1
  run "sequential write, 8 jobs, 1 MiB blocks, 2 GiB each" --rw=write --bs=1M \
    --size=2g --numjobs=8
  run "random write, 4 jobs, 64 KiB blocks, 2 GiB each" --rw=randwrite --bs=64k \
    --size=2g --numjobs=4
  run "sequential read, 1 job, 1 MiB blocks, 8 GiB (direct)" --rw=read --bs=1M \
    --size=8g --numjobs=1 --direct=1
} | tee results/disk.txt
rmdir data/disktest
