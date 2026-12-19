"""Print a JSON list [{id,url,title}] of the top-N popular videos (or the URLs given)."""
import json, os, subprocess, sys, tempfile

if os.environ.get("USE_RELEASE", "").lower() == "true":
    r = subprocess.run(["gh", "release", "view", "videos", "--json", "assets", "--jq", ".assets[].name"], capture_output=True, text=True)
    names = [n for n in r.stdout.split() if n.endswith(".mp4")]
    if not names:
        sys.stderr.write("No .mp4 assets in release 'videos'\n" + r.stderr); sys.exit(1)
    print(json.dumps([{"id": n[:-4], "url": "release", "title": n[:-4]} for n in names]))
    sys.exit(0)

top_n = int(os.environ.get("TOP_N", "10"))
urls = [u.strip() for u in os.environ.get("URLS", "").splitlines() if u.strip()]
channel = os.environ.get("CHANNEL_URL", "")
cookies = os.environ.get("YT_COOKIES", "")

args = ["yt-dlp", "--flat-playlist", "-J", "--no-warnings"]
if cookies:
    f = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False)
    f.write(cookies); f.close()
    args += ["--cookies", f.name]

videos = []
if urls:
    for u in urls[:top_n]:
        r = subprocess.run(args + ["--no-playlist", u], capture_output=True, text=True)
        try:
            j = json.loads(r.stdout)
            videos.append({"id": j["id"], "url": f"https://www.youtube.com/watch?v={j['id']}", "title": j.get("title", j["id"])})
        except Exception:
            vid = u.split("v=")[-1].split("&")[0].split("/")[-1]
            videos.append({"id": vid, "url": u, "title": vid})
else:
    r = subprocess.run(args + ["--playlist-end", str(top_n), channel], capture_output=True, text=True)
    if r.returncode != 0 or not r.stdout.strip():
        sys.stderr.write(r.stderr + "\nChannel listing blocked. Re-run with the 'urls' input filled in.\n")
        sys.exit(1)
    for e in json.loads(r.stdout).get("entries", [])[:top_n]:
        videos.append({"id": e["id"], "url": f"https://www.youtube.com/watch?v={e['id']}",
                       "title": (e.get("title") or e["id"]).replace('"', "'").replace("\n", " ")})

for v in videos:  # keep titles shell/YAML safe
    v["title"] = "".join(c for c in v["title"] if c.isalnum() or c in " -_.,'")
print(json.dumps(videos))
