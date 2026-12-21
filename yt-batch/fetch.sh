#!/usr/bin/env bash
# usage: fetch.sh <video_id> <url> <out.mp4>
# Tries, in order: (1) pre-uploaded GitHub Release asset, (2) yt-dlp (+ cookies), (3) a cobalt-style download API.
set -u
ID="$1"; URL="$2"; OUT="$3"
ok() { [ -s "$OUT" ] && ffprobe -v error -show_entries format=duration -of csv=p=0 "$OUT" >/dev/null 2>&1; }

# 0) Direct download link pasted by the user (lines: VIDEOID=https://...)
if [ -n "${DIRECT_LINKS:-}" ]; then
  L=$(printf '%s\n' "$DIRECT_LINKS" | grep -F "$ID=" | head -1 | cut -d= -f2-)
  if [ -n "$L" ]; then curl -fL --retry 3 -o "$OUT" "$L" && ok && { echo "source: direct link"; exit 0; }; echo "direct link failed"; fi
fi

# 1) Release asset named <id>.mp4 under tag "videos" (upload them from a machine where downloads work)
gh release download videos -p "$ID.mp4" -O "$OUT" --clobber 2>/dev/null && ok && { echo "source: release asset"; exit 0; }

# 1b) Apify YouTube download actor (free $5/month plan) - needs secret APIFY_TOKEN
if [ -n "${APIFY_TOKEN:-}" ] && [ -f yt-batch/apify_fetch.py ]; then
  AURL=$(python3 yt-batch/apify_fetch.py "$URL" 2> apify.err); cat apify.err
  if [ -n "$AURL" ]; then
    SEP='?'; case "$AURL" in *\?*) SEP='&';; esac
    curl -fL --retry 3 -o "$OUT" "$AURL" || curl -fL --retry 3 -o "$OUT" "${AURL}${SEP}token=$APIFY_TOKEN"
    ok && { echo "source: apify"; exit 0; }
  fi
fi

# 2) yt-dlp
COOK=()
if [ -n "${YT_COOKIES:-}" ]; then printf '%s' "$YT_COOKIES" > cookies.txt; COOK=(--cookies cookies.txt); fi
FMT=(-f "bv*[height<=720]+ba/b[height<=720]/b" --merge-output-format mp4 -o "$OUT")
if [ -n "${BRIGHTDATA_PROXY:-}" ]; then
  yt-dlp --proxy "$BRIGHTDATA_PROXY" "${COOK[@]}" --js-runtimes node "${FMT[@]}" "$URL" && ok && { echo "source: yt-dlp via Bright Data proxy"; exit 0; }
  yt-dlp --proxy "$BRIGHTDATA_PROXY" "${COOK[@]}" "${FMT[@]}" "$URL" && ok && { echo "source: yt-dlp via Bright Data proxy (no js)"; exit 0; }
fi
yt-dlp "${COOK[@]}" --js-runtimes node "${FMT[@]}" "$URL" && ok && { echo "source: yt-dlp"; exit 0; }
yt-dlp "${COOK[@]}" "${FMT[@]}" "$URL" && ok && { echo "source: yt-dlp (no js runtime)"; exit 0; }

# 3) cobalt-compatible API (self-hosted or one you have a key for)
if [ -n "${COBALT_API_URL:-}" ]; then
  AUTH=(); [ -n "${COBALT_API_KEY:-}" ] && AUTH=(-H "Authorization: Api-Key $COBALT_API_KEY")
  RESP=$(curl -s -X POST "$COBALT_API_URL" -H "Accept: application/json" -H "Content-Type: application/json" "${AUTH[@]}" \
         -d "{\"url\":\"$URL\",\"videoQuality\":\"720\"}")
  DL=$(printf '%s' "$RESP" | python3 -c 'import sys,json; j=json.load(sys.stdin); print(j.get("url",""))')
  if [ -n "$DL" ]; then curl -sL "$DL" -o "$OUT"; ok && { echo "source: cobalt"; exit 0; }; fi
  echo "cobalt response: $RESP"
fi

echo "=========== APIFY REASON (last lines) ==========="; tail -n 6 apify.err 2>/dev/null; echo "================================================"
echo "ERROR: could not obtain $ID. Upload $ID.mp4 to the 'videos' release or set YT_COOKIES / COBALT_API_URL." >&2
exit 1
