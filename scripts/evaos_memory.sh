#!/bin/sh
# Provision Eva's memory tiers on an EvaOS host: select the bundled memory-archive provider,
# install maintenance scripts in the profile and schedule daily and weekly
# no-agent jobs. Idempotent; --check verifies without changing anything.
set -eu
umask 077

home=/srv/eva-home
dir=$(cd "$(dirname "$0")/.." && pwd -P)
mode=install
dry_run=false
while [ "$#" -gt 0 ]; do
    case "$1" in
        --eva-home) shift; home=${1:?--eva-home needs a value}; shift ;;
        --dir) shift; dir=${1:?--dir needs a value}; shift ;;
        --check)
            [ "$mode" = install ] || { echo "Usage: $0 [--eva-home DIR] [--dir DIR] [--check] [--dry-run]" >&2; exit 2; }
            mode=check
            shift
            ;;
        --dry-run) dry_run=true; shift ;;
        -h|--help) sed -n '2,4p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "Usage: $0 [--eva-home DIR] [--dir DIR] [--check] [--dry-run]" >&2; exit 2 ;;
    esac
done

export HERMES_HOME="$home"
eva_bin=${EVA_BIN:-/root/.local/bin/eva}
[ -x "$eva_bin" ] || eva_bin=$(command -v eva 2>/dev/null || true)
[ -n "$eva_bin" ] && [ -x "$eva_bin" ] || { echo "Eva launcher not found." >&2; exit 1; }
plugin="$dir/plugins/memory/memory-archive"
[ -d "$plugin" ] || { echo "Missing bundled provider at $plugin." >&2; exit 1; }
scripts="$home/scripts"
missing=0

run() {
    if $dry_run; then
        printf '  %s\n' "$*"
    else
        "$@"
    fi
}

say() { printf '==> %s\n' "$*"; }

# 1. scripts (copied under the names the running cron jobs use on this appliance)
check_file() { [ -f "$2" ] && cmp -s "$1" "$2"; }
for pair in "archive_recall.py:archive_recall.py" "curator.py:archive_curator.py" \
            "eval.py:memory_eval.py" "eval_set.json:memory_eval_set.json" \
            "distill.py:memory_distill.py"; do
    src="$plugin/${pair%%:*}"; dst="$scripts/${pair##*:}"
    # Expected answers belong to this host. Only seed the sample questions once.
    if [ "${pair%%:*}" = eval_set.json ] && [ -s "$dst" ]; then
        continue
    fi
    if [ "$mode" = check ]; then
        check_file "$src" "$dst" || { echo "missing or stale: $dst"; missing=1; }
    else
        say "Installing ${pair##*:}"
        run mkdir -p "$scripts"
        run cp "$src" "$dst"
        run chmod 600 "$dst"
    fi
done

# 2. provider selection (bundled provider: no plugins.enabled entry is needed)
provider_ok() { [ "$("$eva_bin" config get memory.provider 2>/dev/null | tail -1)" = memory-archive ]; }
if [ "$mode" = check ]; then
    provider_ok || { echo "memory.provider is not memory-archive"; missing=1; }
    "$eva_bin" memory status 2>/dev/null | grep -q 'Provider: *memory-archive' || { echo "provider memory-archive not available"; missing=1; }
else
    say "Selecting the memory-archive provider"
    run "$eva_bin" config set memory.provider memory-archive
fi

# 3. weekly curator and eval, daily distillation
job_ok() { "$eva_bin" cron list 2>/dev/null | grep -q "Name: *$1"; }
for job in "Archive memory curator:archive_curator.py:30 5 * * 0" \
           "Memory recall eval:memory_eval.py:45 5 * * 0" \
           "Memory distill:memory_distill.py:15 4 * * *"; do
    name=${job%%:*}; rest=${job#*:}; script=${rest%%:*}; when=${rest#*:}
    if [ "$mode" = check ]; then
        job_ok "$name" || { echo "missing cron job: $name"; missing=1; }
    elif job_ok "$name"; then
        say "Cron job already present: $name"
    else
        say "Creating cron job: $name"
        run "$eva_bin" cron create "$when" --name "$name" --script "$script" --no-agent --deliver local
    fi
done

if [ "$mode" = check ]; then
    if [ "$missing" -eq 0 ]; then echo "EvaOS memory: ok"; exit 0; fi
    echo "EvaOS memory: attention needed" >&2
    exit 1
fi
say "Memory tier provisioned. Restart the gateway to load the provider."
