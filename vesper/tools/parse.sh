#!/usr/bin/env bash
set -e
cd "$(dirname "$0")/.."
export XDG_DATA_HOME="$PWD/.local/data" XDG_CACHE_HOME="$PWD/.local/cache" XDG_CONFIG_HOME="$PWD/.local/config"
godot="$GODOT_BIN"
if [[ -z "$godot" ]]; then godot=.tools/godot; fi
if [[ ! -x "$godot" ]]; then godot=godot; fi
"$godot" --headless --path client -s res://tests/compile.gd
