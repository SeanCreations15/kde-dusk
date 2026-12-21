"""Validate the staged profile against the installed full editor's schema."""
import json
import sys
from pathlib import Path

sys.path.insert(0,sys.argv[1])
from panel_sync.options import validate
from panel_sync.workspace import FIELDS

path=Path(sys.argv[2])
data=json.loads(path.read_text())
# JSON.stringify drops trailing .0 for whole-valued QML numbers.
if type(data.get("width")) is int:
    data["width"]=float(data["width"])
for key,value in data.get("desktopChanges",{}).items():
    if type(value) is int and key in FIELDS and type(FIELDS[key][2]) is float:
        data["desktopChanges"][key]=float(value)
path.write_text(json.dumps(validate(data),indent=2))
