import hashlib
import os
from configparser import ConfigParser
from pathlib import Path

from panel_sync.options import PAGES


def install_scheme(options, base=Path("/usr/share/color-schemes/BreezeDark.colors")):
    colors = {key: options[key] for key, *_ in PAGES["Colours"]}
    name = "Dusk" + hashlib.sha256(str(colors).encode()).hexdigest()[:10]
    folder = (
        Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share")
        / "color-schemes"
    )
    scheme = ConfigParser(interpolation=None)
    scheme.optionxform = str
    scheme.read_string(base.read_text())
    scheme["General"].update(Name="Dusk " + name[4:], ColorScheme=name)

    def rgb(key):
        return ",".join(map(str, bytes.fromhex(colors[key][1:])))

    for section in scheme.sections():
        if section.startswith("Colors:"):
            scheme[section].update(
                DecorationFocus=rgb("Focus"),
                DecorationHover=rgb("Hover"),
                ForegroundLink=rgb("Link"),
            )
    for role in ("Window", "Button", "Selection", "View"):
        scheme["Colors:" + role].update(
            BackgroundNormal=rgb(role),
            ForegroundNormal=rgb("SelectedText" if role == "Selection" else "Text"),
        )
    scheme["Colors:View"]["BackgroundAlternate"] = rgb("Alternate")
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / (name + ".colors")
    if not dest.exists():
        with dest.open("x") as out:
            scheme.write(out, space_around_delimiters=False)
    return name
