"""Refresh JoSAA 2026–27 directory using a downloaded instituteview.aspx."""
import html
import json
import re
import sys
from pathlib import Path

entries = {}
for code, name in re.findall(r'lblinstcd">(\d+)\s*<br/>\s*([^<]+)', Path(sys.argv[1]).read_text()):
    if int(code) >= 400:
        continue
    group = {"124": "IISc", "232": "IIEST", "327": "IIIT site"}.get(
        code, {"1": "IIT", "2": "NIT", "3": "IIIT"}[code[0]])
    entries[code] = [group, " ".join(html.unescape(name).split())]
assert len(entries) == 82 and "Gandhinagar" in entries["111"][1]
for name in "Berhampur Bhopal Kolkata Mohali Pune Thiruvananthapuram Tirupati".split():
    entries[name] = ["IISER", name]
Path("frontend/plant/catalogue.json").write_text(json.dumps(entries, indent=2)+"\n")
