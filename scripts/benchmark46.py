"""One sample per checkout. Use identical filesystem and environment."""
import gzip
import json
import re
import resource
import time
from pathlib import Path

start=time.perf_counter()
from src.server import app
seconds=time.perf_counter()-start
html=Path("frontend/index.html").read_bytes()
assets=re.findall(r'(?:src|href)="\./((?:js|css)/[^"?]+)',html.decode())
files=[html]+[Path("frontend",asset).read_bytes() for asset in assets]
print(json.dumps(dict(importSeconds=seconds,peakMiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
                      files=len(files),bytes=sum(map(len,files)),gzipBytes=sum(len(gzip.compress(b,mtime=0)) for b in files))))
