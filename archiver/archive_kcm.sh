#!/bin/bash
set -o pipefail
# Archive King County Metro GTFS-Realtime feeds (public, no key needed).
# Run by launchd every 60 s. Vehicle positions every run, trip updates every 2nd minute,
# static GTFS once a day. Files: data/YYYY-MM-DD/HHMMSS_<feed>.pb.gz (UTC).
BASE="$(cd "$(dirname "$0")" && pwd)"
DAY=$(date -u +%F); TS=$(date -u +%H%M%S); MIN=$(date -u +%M)
OUT="$BASE/data/$DAY"; mkdir -p "$OUT" "$BASE/static"
RT=https://s3.amazonaws.com/kcm-alerts-realtime-prod
fetch() { curl -sf --max-time 40 "$RT/$1.pb" | gzip -9 > "$OUT/${TS}_$1.pb.gz" || { rm -f "$OUT/${TS}_$1.pb.gz"; echo "$(date -u +%FT%TZ) fail $1" >> "$BASE/errors.log"; }; }
fetch vehiclepositions
if [ $((10#$MIN % 2)) -eq 0 ]; then fetch tripupdates; fi
if [ ! -f "$BASE/static/google_transit_$DAY.zip" ]; then
  curl -sfL --max-time 120 -o "$BASE/static/google_transit_$DAY.zip" https://metro.kingcounty.gov/GTFS/google_transit.zip \
    || { rm -f "$BASE/static/google_transit_$DAY.zip"; echo "$(date -u +%FT%TZ) fail static" >> "$BASE/errors.log"; }
fi
