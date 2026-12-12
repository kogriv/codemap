#!/bin/bash
# codemap-devkit:post-commit v{{devkit_version}} — managed by the codemap devkit; local, not in the repository.
# Git normally returns immediately. Use local codemap.hookMode=foreground for
# runners that tear down the whole session, or off to skip new work.
ROOT=$(git rev-parse --show-toplevel) || exit 1
cd "$ROOT" || exit 1
C={{pin_assign}}
mkdir -p .codemap/devkit || exit 1
LOG=.codemap/rebuild.log
pending=.codemap/rebuild.again
graph={{graph_sh}}
stage={{graph_next_sh}}

log() {
  echo "$(date -Is) $*" >> "$LOG"
}

# Preserve embedded/trailing newlines in a configured value. Only exit 1
# (key absent) selects the default.
mode=$(git config --local --get codemap.hookMode && printf .)
case $? in
  0) mode=${mode%$'\n.'} ;;
  1) mode=background ;;
  *) log "FAILED to read codemap.hookMode"; exit 1 ;;
esac
case "$mode" in
  off) exit 0 ;;
  background|foreground) ;;
  *) log "FAILED invalid codemap.hookMode (expected background, foreground or off)"; exit 1 ;;
esac

stop() {
  if [ -n "$bpid" ]; then
    kill -TERM -- "-$bpid" 2>/dev/null
  fi
  log "stopped by a signal"
  exit 143
}

fresh() {
  [[ -f "$1" && ! -L "$1" && -s "$1" ]] && [ "$(stat -c %Y "$1")" -gt 1 ]
}

publish() {
  local backup="$stage.meta.json.previous"
  rm -f "$backup" || return 1
  if [[ -e "$graph.meta.json" || -L "$graph.meta.json" ]]; then
    ln -T "$graph.meta.json" "$backup" || return 1
  fi
  # The graph rename wakes readers. These renames cannot be atomic as a pair.
  mv -T "$stage.meta.json" "$graph.meta.json" || return 1
  if ! mv -T "$stage" "$graph"; then
    if [[ -e "$backup" || -L "$backup" ]]; then
      mv -T "$backup" "$graph.meta.json"
    else
      rm -f "$graph.meta.json"
    fi
    return 1
  fi
  rm -f "$backup"
  return 0
}

rebuild() {
  local kind=full start commit rc interrupted=
  start=$(date +%s)
  commit=$(git log --oneline -1 | cut -c1-60)
  # Refresh the deep sample daily. CODEMAP_FULL=1 forces a fresh sample.
  if [[ -z "${CODEMAP_FULL:-}" && -s "$graph" && -s "$graph.meta.json" ]] &&
     [ -n "$(find .codemap/last_full -mmin -1440 2>/dev/null)" ]; then
    kind=incremental
  fi
  log "START $commit $kind"
  rm -f "$stage" "$stage.meta.json" || return 1
  if [ "$kind" = incremental ]; then
    # Both seeds must be rewritten, even when their contents stay identical.
    cp "$graph" "$stage" && cp "$graph.meta.json" "$stage.meta.json" &&
      touch -m -d @1 "$stage" "$stage.meta.json" || return 1
    nice -n 19 $C build {{package_sh}} --deep --repeat 2 {{build_args}} --incremental -o {{graph_next_sh}} --recipe-output {{graph_sh}} &
  else
    nice -n 19 $C build {{package_sh}} --deep --repeat 2 {{build_args}} -o {{graph_next_sh}} --recipe-output {{graph_sh}} &
  fi
  bpid=$!
  wait "$bpid"; rc=$?
  bpid=""
  if [ "$rc" -ne 0 ]; then
    echo "build exited $rc" >&2
    return 1
  fi
  if ! fresh "$stage" || ! fresh "$stage.meta.json"; then
    echo "missing, empty or unchanged staged output" >&2
    return 1
  fi

  # Defer ordinary cancellation through the two renames and possible rollback.
  trap 'interrupted=1' TERM INT HUP
  publish; rc=$?
  trap stop TERM INT HUP
  [ -z "$interrupted" ] || stop
  [ "$rc" -eq 0 ] || return 1
  [ "$kind" = full ] && touch .codemap/last_full
  if $C devkit index --root "$ROOT" >/dev/null; then
    log "$commit $kind ok $(( $(date +%s)-start ))s"
  else
    log "$commit $kind ok, index FAILED, see rebuild.log.err"
  fi
}

supervise() {
  set -m  # Give the build and its workers a group the trap can terminate.
  bpid=""
  trap stop TERM INT HUP
  local rc=0
  while :; do
    if [ "$mode" = foreground ]; then
      flock 9 || { log "FAILED to lock rebuild"; return 1; }
    else
      flock -n -E 75 9
      case $? in
        0) ;;
        75) return 0 ;;  # Busy. The owner will check our marker.
        *) log "FAILED to lock rebuild"; return 1 ;;
      esac
    fi
    if [ -e "$pending" ]; then
      rm -f "$pending" || { log "FAILED to clear rebuild request"; return 1; }
      rebuild 2>"$LOG.err" || { log "FAILED, see rebuild.log.err"; rc=1; }
    fi
    # Unlock BEFORE checking again. A requester that saw a busy lock
    # already left its marker, and a later requester can take the lock.
    flock -u 9 || return 1
    [ -e "$pending" ] || return "$rc"
  done
}

touch "$pending" || exit 1
exec 9>.codemap/rebuild.lock </dev/null >/dev/null 2>&1 || exit 1
set -m  # Separate the asynchronous supervisor from Git's group at spawn.
if [ "$mode" = foreground ]; then
  supervise
else
  supervise &
fi
