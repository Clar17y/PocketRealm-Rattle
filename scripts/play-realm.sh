#!/usr/bin/env bash
# Runs from the directory assembled by build-realm.sh, regardless of cwd.
set -euo pipefail
umask 077
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
if [[ ${1:-} == --party ]]; then
    if (( $# < 2 )) || [[ -z $2 ]]; then
        printf '%s\n' 'Usage: ./play --party PRIVATE_DIRECTORY [PORT [NAME NAME ...]]' >&2
        exit 2
    fi
    shift
    save=$1
    shift
    port=${1:-0}
    if (( $# )); then shift; fi
    mode=(live party "$@")
else
    save=${1:-"${XDG_DATA_HOME:-$HOME/.local/share}/pocketrealm-rattle"}
    port=${2:-0}
    mode=()
fi
[[ -x "$here/pocketrealm" && -s "$here/assets/style.css" ]] || {
    printf '%s\n' 'Use the play script in the built game directory.' >&2
    exit 1
}
mkdir -p -- "$save"
exec "$here/pocketrealm" "$save" "$here/assets" "$port" "${mode[@]}"
