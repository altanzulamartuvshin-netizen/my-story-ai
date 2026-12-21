#!/bin/bash
set -euo pipefail
# The underlay and full frame originate from the same Blender camera and geometry.
python film_sunroom_denoise.py plate.png roompass.png
ffmpeg -nostdin -v error -n -i master_e.png -pix_fmt rgb24 -f rawvideo -threads 1 light.rgb
ffmpeg -nostdin -v error -n -i master_e.png -i roompass.png -filter_complex '[0:v][1:v]overlay=360:0:format=rgb,format=rgb24' -f rawvideo -threads 1 room.rgb
test "$(stat --format=%s room.rgb)" = 6220800
test "$(stat --format=%s light.rgb)" = 6220800
