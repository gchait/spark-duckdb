#!/bin/bash
# Set up one fresh server made with keys/cloud-init.yaml: wait for cloud-init, copy the
# code and query repositories to /root/sd, build the image, make /root/venv with the
# generator's packages, and generate each given scale factor.
#
# usage: hetzner_setup.sh PUBLIC_IP [SF ...]
set -e
cd "$(dirname "${0}")/.."
ip=${1}
shift
ssh_to() { ssh -i keys/id_ed25519 -o UserKnownHostsFile=keys/known_hosts \
  -o StrictHostKeyChecking=accept-new \
  -o ConnectTimeout=10 "root@${ip}" "${@}"; }
until ssh_to 'cloud-init status --wait >/dev/null 2>&1; command -v docker' \
  > /dev/null 2>&1; do sleep 10; done
tar cf - bench docker scripts data/polars-benchmark data/coiled-benchmarks | ssh_to \
  'mkdir -p /root/sd && tar xf - -C /root/sd'
ssh_to "cd /root/sd && mkdir -p results \
    && docker build -q -t sdbench docker >/dev/null \
    && python3 -m venv /root/venv \
    && /root/venv/bin/pip -q install tpchgen-cli==4.0.0 duckdb==2.0.1 pyarrow==26.0.1 \
    && VENV=/root/venv bash scripts/generate.sh ${*}"
echo "${ip} ready"
