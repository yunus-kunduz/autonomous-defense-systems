#!/usr/bin/env bash
# Start ArduCopter SITL with fixed ports and deterministic physics settings.
#
# This is a desktop/SITL helper, not flight evidence. Run start_headless_sim.sh first.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARDUPILOT_HOME="${ARDUPILOT_HOME:-$HOME/ardupilot}"
SITL_OUT="${SITL_OUT:-127.0.0.1:14555}"
SITL_SPEEDUP="${SITL_SPEEDUP:-1}"
SITL_SYSID="${SITL_SYSID:-1}"
SITL_PARAM_FILE="${SITL_PARAM_FILE:-$ROOT/config/sitl_deterministic.param}"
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

SIM_VEHICLE="$ARDUPILOT_HOME/Tools/autotest/sim_vehicle.py"
if [[ ! -f "$SIM_VEHICLE" ]]; then
    echo "sim_vehicle.py not found under ARDUPILOT_HOME: $ARDUPILOT_HOME" >&2
    exit 1
fi
if [[ ! -f "$SITL_PARAM_FILE" ]]; then
    echo "SITL parameter file not found: $SITL_PARAM_FILE" >&2
    exit 1
fi
if ! [[ "$SITL_SPEEDUP" =~ ^[0-9]+$ ]] || [[ "$SITL_SPEEDUP" -lt 1 ]]; then
    echo "SITL_SPEEDUP must be a positive integer" >&2
    exit 2
fi
if ! [[ "$SITL_SYSID" =~ ^[0-9]+$ ]] || [[ "$SITL_SYSID" -lt 1 ]]; then
    echo "SITL_SYSID must be a positive integer" >&2
    exit 2
fi

CMD=(
    python3 "$SIM_VEHICLE"
    -v ArduCopter
    -f gazebo-iris
    --model JSON
    --speedup "$SITL_SPEEDUP"
    --sysid "$SITL_SYSID"
    --out="$SITL_OUT"
    --add-param-file="$SITL_PARAM_FILE"
    -w
)
CMD+=("${EXTRA_ARGS[@]}")

if [[ "$DRY_RUN" -eq 1 ]]; then
    printf 'cd %q\n' "$ARDUPILOT_HOME"
    printf '%q ' "${CMD[@]}"
    printf '\n'
    exit 0
fi

cd "$ARDUPILOT_HOME"
exec "${CMD[@]}"
