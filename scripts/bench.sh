#!/bin/bash
# Start, stop or check the full sweep (scripts/overnight.sh) in the background. Stopping
# loses only the query that is running; starting again skips everything already in
# results/sweep.jsonl.
# usage: bench.sh start|stop|status
cd "$(dirname "${0}")/.." || exit 1
pidfile=data/sweep.pid
running() { [ -f "${pidfile}" ] && kill -0 "$(cat "${pidfile}")" 2> /dev/null; }
case ${1} in
start)
  running && {
    echo "already running"
    exit 1
  }
  # shellcheck disable=SC2016 # the inner shell expands these
  setsid bash -c 'echo $$ >"$0"; exec scripts/overnight.sh' "${pidfile}" \
    >> data/sweep.log 2>&1 &
  sleep 1
  echo "started, log in data/sweep.log"
  ;;
stop)
  running || {
    echo "not running"
    exit 0
  }
  pgid=$(cat "${pidfile}")
  kill -TERM -- -"${pgid}"
  # the queue script exits at once, but the sweep keeps going while it removes its
  # container and spill directory
  while pgrep -g "${pgid}" > /dev/null; do sleep 1; done
  docker ps -aq --filter name=sdbench- | xargs -r docker rm -f > /dev/null
  rm -f "${pidfile}"
  echo "stopped; results so far are kept in results/sweep.jsonl"
  ;;
status)
  running && echo "running" || echo "not running"
  echo "$(wc -l < results/sweep.jsonl 2> /dev/null || echo 0) runs recorded"
  tail -3 data/sweep.log 2> /dev/null
  ;;
*)
  echo "usage: ${0} start|stop|status"
  exit 1
  ;;
esac
