#!/bin/bash
# Prepare servers for scripts/cluster_run.py once the first holds /root/sd with
# data/sf100-relaxed and the others hold /root/sd without data: copy the first server's
# data to the others over the private network, check every copy is byte-identical, then
# print each server's hardware (scripts/host_info.sh) and the private network's
# throughput from the first server to each other one (iperf3, 10 s).
#
# usage: cluster_prepare.sh HEAD_PUBLIC OTHER_PUBLIC=OTHER_PRIVATE ...
set -e
cd "$(dirname "${0}")/.."
ssh_to() { ssh -i keys/id_ed25519 -o UserKnownHostsFile=keys/known_hosts \
  -o StrictHostKeyChecking=accept-new "root@${1}" "${2}"; }
head=${1}
shift
pub=$(ssh_to "${head}" 'test -f /root/.ssh/cluster ||
  ssh-keygen -q -t ed25519 -N "" -f /root/.ssh/cluster; cat /root/.ssh/cluster.pub')
inner="ssh -i /root/.ssh/cluster -o StrictHostKeyChecking=accept-new"
sum='cd /root/sd/data/sf100-relaxed && find . -type f | sort | xargs md5sum | md5sum'
for node in "${@}"; do
  ssh_to "${node%=*}" \
    "grep -qF '${pub}' /root/.ssh/authorized_keys ||
      echo '${pub}' >> /root/.ssh/authorized_keys"
done
for node in "${@}"; do
  ssh_to "${head}" \
    "cd /root/sd/data && tar cf - sf100-relaxed |
      ${inner} root@${node#*=} 'tar xf - -C /root/sd/data'" &
done
wait
want=$(ssh_to "${head}" "${sum}")
for node in "${@}"; do
  got=$(ssh_to "${node%=*}" "${sum}")
  [ "${got}" = "${want}" ] || {
    echo "data on ${node%=*} differs from the first server" >&2
    exit 1
  }
done
echo "data identical on $((${#} + 1)) servers"
for host in "${head}" "${@%=*}"; do
  ssh_to "${host}" 'bash /root/sd/scripts/host_info.sh'
done
for node in "${@}"; do
  ssh_to "${node%=*}" 'iperf3 -s -D -1 >/dev/null'
  echo "iperf3 to ${node#*=}:" \
    "$(ssh_to "${head}" "iperf3 -c ${node#*=} -t 10 -f g" | grep receiver)"
done
