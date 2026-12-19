#!/usr/bin/env bash
# Start the headless Gazebo physics server for the IBVS SITL demo.
#
# The ArduPilot Gazebo plugin and world paths default to a standard source checkout. Set
# ARDUPILOT_GAZEBO_HOME or GZ_SIM_WORLD to match a different installation.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARDUPILOT_GAZEBO_HOME="${ARDUPILOT_GAZEBO_HOME:-$HOME/ardupilot_gazebo}"
GZ_SIM_WORLD="${GZ_SIM_WORLD:-iris_runway.sdf}"
DRY_RUN=0

for arg in "$@"; do
    case "$arg" in
        --dry-run)
            DRY_RUN=1
            ;;
        *)
            echo "unknown argument: $arg" >&2
            exit 2
            ;;
    esac
done

export GZ_SIM_SYSTEM_PLUGIN_PATH="${ARDUPILOT_GAZEBO_HOME}/build${GZ_SIM_SYSTEM_PLUGIN_PATH:+:${GZ_SIM_SYSTEM_PLUGIN_PATH}}"
export GZ_SIM_RESOURCE_PATH="${ARDUPILOT_GAZEBO_HOME}/models:${ARDUPILOT_GAZEBO_HOME}/worlds${GZ_SIM_RESOURCE_PATH:+:${GZ_SIM_RESOURCE_PATH}}"

if [[ "$DRY_RUN" -eq 1 ]]; then
    printf 'GZ_SIM_SYSTEM_PLUGIN_PATH=%q\n' "$GZ_SIM_SYSTEM_PLUGIN_PATH"
    printf 'GZ_SIM_RESOURCE_PATH=%q\n' "$GZ_SIM_RESOURCE_PATH"
    printf 'gz sim -s -r %q\n' "$GZ_SIM_WORLD"
    exit 0
fi

if ! command -v gz >/dev/null 2>&1; then
    echo "gz is not on PATH; install Gazebo Harmonic or set up its environment." >&2
    exit 127
fi
if [[ ! -d "$ARDUPILOT_GAZEBO_HOME/build" ]]; then
    echo "missing Gazebo plugin build directory: $ARDUPILOT_GAZEBO_HOME/build" >&2
    exit 1
fi

cd "$ROOT"
exec gz sim -s -r "$GZ_SIM_WORLD"
