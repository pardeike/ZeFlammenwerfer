#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
export PYTHONDONTWRITEBYTECODE=1
export NUGET_PACKAGES="${NUGET_PACKAGES:-$root/artifacts/nuget}"
mkdir -p artifacts/logs
log="$root/artifacts/logs/build.log"
exec 3>&1
exec >"$log" 2>&1
step="arguments"
trap 'status=$?; if (( status != 0 )); then printf "Failed: %s (exit %s). Log: %s\n" "$step" "$status" "$log" >&3; tail -25 "$log" >&3; fi' EXIT
build_pid=""
cancel() {
    if [[ -n "$build_pid" ]]; then
        kill -TERM "$build_pid" 2>/dev/null || true
        wait "$build_pid" 2>/dev/null || true
    fi
    exit "$1"
}
trap 'cancel 130' INT
trap 'cancel 143' TERM
package=false
check=false
args=(build Source/ZeFlammenwerfer.csproj -v:q --disable-build-servers)
for arg in "$@"; do
    case "$arg" in
        --package) package=true ;;
        --check) check=true; package=true ;;
        --stop-rimworld|--restart-rimworld)
            printf 'This workflow never starts or stops RimWorld.\n' >&2
            exit 2 ;;
        --no-stop-rimworld) ;;
        *) args+=("$arg") ;;
    esac
done
if "$package"; then
    args+=(-t:PackageMod -p:RIMWORLD_MOD_DIR=)
fi
step="verify frozen payload"
python3 scripts/package.py verify
step="build 1.7 main and companion"
python3 - "${args[@]}" <<'PY' &
import os
import signal
import subprocess
import sys
process = subprocess.Popen(["dotnet", *sys.argv[1:]], start_new_session=True)
def cancel(signum, frame):
    try:
        os.killpg(process.pid, signum)
    except ProcessLookupError:
        pass
signal.signal(signal.SIGINT, cancel)
signal.signal(signal.SIGTERM, cancel)
status = process.wait()
sys.exit(status if status >= 0 else 128 - status)
PY
build_pid=$!
wait "$build_pid"
build_pid=""
if "$check"; then
    step="disposable install and ZIP checks"
    python3 -m unittest discover -s scripts -p test_workflow.py
fi
step="verify frozen payload after build"
python3 scripts/package.py verify
printf 'ok\n' >&3
