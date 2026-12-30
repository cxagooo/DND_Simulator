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
if [[ -z "$RES" ]]; then RES=1440x864; fi
if [[ "$1" == --headless ]]; then
    shift
    "$godot" --headless --path client -s res://tests/hud.gd -- "$@"
else
    xvfb-run -a -s "-screen 0 2048x1200x24" "$godot" --path client --resolution "$RES" --audio-driver Dummy -s res://tests/hud.gd -- "$@"
fi
