#!/bin/sh
# Rebuild browser delivery assets from the original Godot textures.
set -eu
cd "$(dirname "$0")/.."
for name in elaine meo giff faces ancestor family rug
do
    case "$name" in
        elaine|meo|giff) width=320 ;;
        faces) width=640 ;;
        *) width=iw ;;
    esac
    ffmpeg -nostdin -hide_banner -loglevel error -y -i "client/art/$name.png" \
        -vf "scale=$width:-1:flags=lanczos" -frames:v 1 -c:v libwebp -quality 90 \
        "web/assets/$name.webp"
done
