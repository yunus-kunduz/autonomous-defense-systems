#!/usr/bin/env bash
# Run the runtime-wired IBVS SITL controller and record a manifest plus JSONL metrics.
#
# Start Gazebo (start_headless_sim.sh) and ArduPilot SITL (start_ardupilot_sitl.sh) first.
# Use --dry-run to validate the setup and print the launch command without opening MAVLink.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="${PYTHON:-python3}"
SEED="${IBVS_SITL_SEED:-0}"
DRY_RUN=0
EXTRA_ARGS=()

while [[ $# -gt 0 ]]; do
    case "$1" in
        --dry-run)
            DRY_RUN=1
            shift
            ;;
        --)
            shift
            EXTRA_ARGS=("$@")
            break
            ;;
        *)
            echo "unknown argument: $1" >&2
            exit 2
            ;;
    esac
done

if ! [[ "$SEED" =~ ^[0-9]+$ ]]; then
    echo "IBVS_SITL_SEED must be a non-negative integer" >&2
    exit 2
fi

REVISION="${IBVS_CODE_REVISION:-}"
if [[ -z "$REVISION" ]] && git -C "$ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    REVISION="$(git -C "$ROOT" rev-parse HEAD)"
fi
if [[ -z "$REVISION" ]]; then
    echo "code revision is required: set IBVS_CODE_REVISION or run from a git checkout" >&2
    exit 1
fi

RUN_ID="${IBVS_RUN_ID:-sitl-seed-${SEED}-$(date -u +%Y%m%dT%H%M%SZ)-$$}"
if ! [[ "$RUN_ID" =~ ^[A-Za-z0-9._-]+$ ]]; then
    echo "IBVS_RUN_ID may contain only letters, digits, dot, underscore, and dash" >&2
    exit 2
fi

LOG_DIR="${IBVS_LOG_DIR:-$ROOT/logs/sitl/$RUN_ID}"
EVENT_LOG="${IBVS_EVENT_LOG:-$LOG_DIR/events.jsonl}"
MANIFEST="${IBVS_MANIFEST:-$LOG_DIR/manifest.json}"
SUMMARY="${IBVS_SUMMARY:-$LOG_DIR/summary.json}"

mkdir -p "$(dirname "$EVENT_LOG")"
mkdir -p "$(dirname "$MANIFEST")"
mkdir -p "$(dirname "$SUMMARY")"

export IBVS_SITL_SEED="$SEED"
export IBVS_RUN_ID="$RUN_ID"
export IBVS_CODE_REVISION="$REVISION"
export IBVS_EVENT_LOG="$EVENT_LOG"
export PYTHONHASHSEED=0
export PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"

"$PYTHON" - "$MANIFEST" "$SEED" "$RUN_ID" "$REVISION" "$EVENT_LOG" "$ROOT/src/sim_ibvs_strike.py" <<'PY'
import json
import os
import sys
from pathlib import Path

manifest_path, seed, run_id, revision, event_log, controller = sys.argv[1:]
payload = {
    "schema_version": "1.0",
    "kind": "ibvs-sitl-manifest",
    "seed": int(seed),
    "run_id": run_id,
    "code_revision": revision,
    "event_log": str(Path(event_log)),
    "controller": str(Path(controller)),
    "pythonhashseed": os.environ.get("PYTHONHASHSEED"),
    "connection": "udp:127.0.0.1:14555",
    "evidence_level": "sitl",
    "note": "SITL/desktop integration only; not flight, bench, or field evidence.",
}
Path(manifest_path).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
PY

if [[ "$DRY_RUN" -eq 1 ]]; then
    printf 'manifest: %s\n' "$MANIFEST"
    printf 'event log: %s\n' "$EVENT_LOG"
    printf 'summary: %s\n' "$SUMMARY"
    printf 'PYTHONPATH=%q %q %q' "$PYTHONPATH" "$PYTHON" "$ROOT/src/sim_ibvs_strike.py"
    printf ' %q' "${EXTRA_ARGS[@]}"
    printf '\n'
    exit 0
fi

status=0
set +e
"$PYTHON" "$ROOT/src/sim_ibvs_strike.py" "${EXTRA_ARGS[@]}"
status=$?
set -e

if [[ -s "$EVENT_LOG" ]]; then
    summary_status=0
    "$PYTHON" -m ibvs_uav.metrics "$EVENT_LOG" --output "$SUMMARY" || summary_status=$?
    if [[ "$status" -eq 0 && "$summary_status" -ne 0 ]]; then
        status="$summary_status"
    else
        printf 'metrics summary: %s\n' "$SUMMARY"
    fi
fi

exit "$status"
