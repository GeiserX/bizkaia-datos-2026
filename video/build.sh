#!/usr/bin/env bash
# Full build of entry (b): check, subtitles, soundtrack, frames, mux, contact sheet.
# Heavy: run it on a machine with several cores.  Usage: video/build.sh [OUTDIR]   (JOBS=8 by default)
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=${1:-video/build}
JOBS=${JOBS:-8}
mkdir -p "$OUT"
uv run python video/render.py --check
uv run python video/subtitles.py "$OUT"
uv run python video/audio.py "$OUT/audio.wav"
uv run python video/render.py --jobs "$JOBS" --out "$OUT"
ffmpeg -y -hide_banner -loglevel error -i "$OUT/video_noaudio.mp4" -i "$OUT/audio.wav" \
  -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -ar 48000 -shortest -movflags +faststart \
  -metadata title="Más viajes, casi las mismas expediciones" -metadata artist="Sergio Fernández Rubio" \
  -metadata language=spa "$OUT/video.mp4"
# contact sheet: one frame from the middle of each beat
rm -f "$OUT"/cs_*.png
i=0
for t in 7 15 22 46 60 74 87 103 117 147; do
  i=$((i + 1))
  ffmpeg -y -hide_banner -loglevel error -ss "$t" -i "$OUT/video.mp4" -frames:v 1 "$(printf "%s/cs_%02d.png" "$OUT" "$i")"
done
ffmpeg -y -hide_banner -loglevel error -framerate 1 -i "$OUT/cs_%02d.png" \
  -vf "scale=640:360,tile=5x2:padding=12:margin=12:color=0x111317" -frames:v 1 "$OUT/contact-sheet.png"
ffprobe -v error -show_entries format=duration:stream=codec_name,width,height,r_frame_rate,pix_fmt \
  -of default=nw=1 "$OUT/video.mp4"
