"""Count required overview files. Gzip totals are estimates, not network timings."""
import gzip
from pathlib import Path
import re
import subprocess


for version in ("489d2e1", "working tree"):
    def read(name):
        if version == "working tree":
            return Path("frontend", name).read_bytes()
        return subprocess.check_output(["git", "show", version+":frontend/"+name])

    html = read("index.html")
    assets = re.findall(r'(?:src|href)="\./((?:js|css)/[^"?]+)', html.decode())
    if version == "489d2e1":
        assets.append("assets/preset_cache.json")
    bodies = [html] + [read(path) for path in assets]
    print(version, len(bodies), sum(map(len, bodies)),
          sum(len(gzip.compress(data, mtime=0)) for data in bodies))
