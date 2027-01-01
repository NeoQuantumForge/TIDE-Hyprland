#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname "$0")/.."
command -v qs >/dev/null || { echo 'Install quickshell first' >&2; exit 1; }
qsb=${QSB:-/usr/lib/qt6/bin/qsb}
if [[ ! -x $qsb ]]; then qsb=/usr/lib64/qt6/bin/qsb; fi
if [[ ! -x $qsb ]]; then qsb=$(command -v qsb || command -v qsb-qt6); fi
rustc --edition 2021 -O services/pulse.rs -o services/tide-pulse
"$qsb" --glsl "100 es,120,150" -o shaders/aurora.frag.qsb shaders/aurora.frag
