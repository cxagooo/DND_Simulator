#!/usr/bin/env bash
set -e
cd "$(dirname "$0")/.."
export XDG_DATA_HOME="$PWD/.local/data" XDG_CACHE_HOME="$PWD/.local/cache" XDG_CONFIG_HOME="$PWD/.local/config"
export VESPER_QA="$PWD/.local/qa"
export LIBGL_ALWAYS_SOFTWARE=1
godot="$GODOT_BIN"
if [[ -z "$godot" ]]; then godot=.tools/godot; fi
if [[ ! -x "$godot" ]]; then godot=godot; fi
python3 tools/fixtures.py
if [[ "$1" == --headless ]]; then
    shift
    "$godot" --headless --path client -s res://tests/render.gd -- "$@"
else
    xvfb-run -a -s "-screen 0 1600x1000x24" "$godot" --path client --resolution 1440x864 --audio-driver Dummy -s res://tests/render.gd -- "$@"
fi
