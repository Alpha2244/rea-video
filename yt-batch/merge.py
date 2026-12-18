"""Merge per-video rea-video outputs into one INDEX.md (read first, then open each VIDEO.md)."""
import pathlib, sys

root = pathlib.Path(sys.argv[1])
print("# Breakdown index\n")
for d in sorted(p for p in root.glob("breakdown-*") if p.is_dir()):
    title = (d / "TITLE.txt").read_text().strip() if (d / "TITLE.txt").exists() else d.name
    url = (d / "URL.txt").read_text().strip() if (d / "URL.txt").exists() else ""
    print(f"## {title}\n- {url}\n- read first: `{d.name}/VIDEO.md`, then `video/timeline.md`; human report: `report.html`\n")
