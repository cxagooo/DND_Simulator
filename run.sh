#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$(realpath "$0")")"
engine="${GODOT_BIN:-}"
if [[ -z "$engine" ]]; then
  if [[ -x .tools/godot ]]; then
    engine="$PWD/.tools/godot"
  elif command -v godot >/dev/null; then
    engine=godot
  elif command -v godot4 >/dev/null; then
    engine=godot4
  else
    echo '请安装 Godot 4.5 或更新的 4.x，或用 GODOT_BIN 指定可执行文件。' >&2
    exit 1
  fi
fi
export XDG_DATA_HOME="$PWD/.local/share" XDG_CACHE_HOME="$PWD/.local/cache" XDG_CONFIG_HOME="$PWD/.local/config"
mkdir -p "$XDG_DATA_HOME" "$XDG_CACHE_HOME" "$XDG_CONFIG_HOME"
exec "$engine" --path "$PWD/game" "$@"
