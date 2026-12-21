"""Install a local dark scheme derived from the installed Breeze Dark."""
from configparser import ConfigParser
from pathlib import Path
import os

base = Path("/usr/share/color-schemes/BreezeDark.colors")
dest = Path(os.getenv("XDG_DATA_HOME") or Path.home()/".local/share") / "color-schemes/Dusk.colors"
scheme = ConfigParser(interpolation=None)
scheme.optionxform = str
scheme.read_string(base.read_text())
scheme["General"].update(Name="Dusk", ColorScheme="Dusk")
for section in scheme.sections():
    if section.startswith("Colors:"):
        scheme[section].update(DecorationFocus="142,168,191", DecorationHover="164,189,209",
                               ForegroundLink="157,188,214")
for name, color in dict(Window="31,38,46", Button="43,53,64", View="23,29,36",
                        Selection="65,89,112").items():
    scheme["Colors:"+name]["BackgroundNormal"] = color
scheme["Colors:View"]["BackgroundAlternate"] = "28,35,43"
dest.parent.mkdir(parents=True, exist_ok=True)
with dest.open("x") as out:
    scheme.write(out, space_around_delimiters=False)
print("Select Dusk in System Settings → Colors. Installed", dest)
