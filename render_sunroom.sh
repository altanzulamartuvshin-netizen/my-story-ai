#!/bin/bash
# Native, 2x2 subpixel coverage in the moving region. Keep every complete frame.
set -euo pipefail
out=${1:?choose a fresh output path}
if test -e "$out"; then echo 'Output must be new' >&2; exit 2; fi
mkdir "$out"
export out
make_section() {
    set -euo pipefail
    local first=$1 last=$(($1+19))
    ./sunroom_raster "$first" "$last" 2 2>"$out/raster_$first.log" | ffmpeg -nostdin -n -v error -threads 1 -f rawvideo -pix_fmt rgb24 -s 1920x1080 -r 24 -i - -start_number "$first" -compression_level 1 -threads 1 "$out/%04d.png"
}
export -f make_section
printf '%s\n' 1 21 41 61 81 101 | xargs -P 6 -n 1 bash -c 'make_section "$1"' _
