#!/bin/bash
# Print what a server actually provides: CPU model and count, memory, and the scratch
# disk's direct sequential write and read speed over 8 GiB (fio, bypassing the page
# cache). Run on the server from /root/sd.
set -e
cd "$(dirname "${0}")/.."
echo "host $(hostname)"
lscpu | grep -E '^(Model name|CPU\(s\)|Thread\(s\) per core|L3 cache):'
free -m | head -2
mkdir -p data/fio
fio --name=seqwrite --filename=data/fio/t --rw=write --bs=1M --size=8G --direct=1 \
  --ioengine=libaio --iodepth=16 \
  --group_reporting | grep -E '^ +WRITE:'
fio --name=seqread --filename=data/fio/t --rw=read --bs=1M --size=8G --direct=1 \
  --ioengine=libaio --iodepth=16 \
  --group_reporting | grep -E '^ +READ:'
rm -rf data/fio
