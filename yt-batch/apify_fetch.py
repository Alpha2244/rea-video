"""Ask an Apify YouTube download actor for a 720p MP4 and print its file URL (stdout). Logs go to stderr.
Retries the whole request when YouTube throttles the actor (nothing is charged for failed rows)."""
import json, os, sys, time, urllib.request, urllib.error

TOKEN = os.environ["APIFY_TOKEN"]
ACTOR = os.environ.get("APIFY_ACTOR", "johnvc~youtube-download-api")
URL = sys.argv[1]
API = "https://api.apify.com/v2"
GIVE_UP = {"VIDEO_PRIVATE", "AGE_RESTRICTED", "OVER_MAX_MINUTES"}  # retrying will not help


def call(method, path, body=None):
    sep = "&" if "?" in path else "?"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"{API}{path}{sep}token={TOKEN}", data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def start():
    inp = {"videoUrls": [URL], "format": "video", "quality": "720p", "videoCodec": "h264", "maxMinutes": 40}
    for _ in range(40):  # free plan allows only a few runs at once: wait for a slot
        try:
            return call("POST", f"/acts/{ACTOR}/runs", inp)["data"]
        except urllib.error.HTTPError as e:
            sys.stderr.write(f"apify start failed {e.code}: {e.read()[:300]!r}\n")
        except Exception as e:
            sys.stderr.write(f"apify start error: {e}\n")
        time.sleep(30)
    return None


last = ""
for attempt in range(1, 8):
    run = start()
    if not run:
        sys.exit(1)
    sys.stderr.write(f"apify attempt {attempt}: run {run['id']} started\n")
    st = run
    end = time.time() + 25 * 60
    while time.time() < end:
        st = call("GET", f"/actor-runs/{run['id']}")["data"]
        if st["status"] in ("SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT"):
            break
        time.sleep(10)
    rows = call("GET", f"/datasets/{st['defaultDatasetId']}/items?format=json")
    for r in rows:
        if r.get("resultType") == "file" and r.get("fileUrl"):
            print(r["fileUrl"])
            sys.exit(0)
    last = json.dumps(rows)[:500]
    sys.stderr.write(f"apify attempt {attempt} gave no file: {last}\n")
    if any(r.get("error") in GIVE_UP for r in rows):
        break
    wait = min(60 * attempt, 300)
    sys.stderr.write(f"waiting {wait}s then retrying (throttling is usually temporary)\n")
    time.sleep(wait)
sys.exit(1)
