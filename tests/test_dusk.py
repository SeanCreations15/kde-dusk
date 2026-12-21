import json
import shutil
import subprocess
import unittest

from panel_sync.dusk import preset
from panel_sync.panels import _apply_script


class DuskTests(unittest.TestCase):
    def test_pins_and_local_tasks(self):
        source = preset({"widgets": []}, "top")
        source["widgets"][1]["config"]["groups"]["General"]["keys"]["launchers"] = "a,b"
        profile = preset(source, "bottom")
        self.assertEqual(profile["properties"]["location"], "bottom")
        keys = profile["widgets"][1]["config"]["groups"]["General"]["keys"]
        self.assertEqual(keys, {"showOnlyCurrentScreen": True, "launchers": "a,b"})

    @unittest.skipUnless(shutil.which("node"), "Node required for JS simulation")
    def test_mixed_scale(self):
        script = """
        const screens = [1969,2743,1969];
        const screenGeometry = i => ({width:screens[i]});
        const panels = screens.map((width,screen)=>({
            screen, minimumLength:width, widgets:()=>[], readConfig:()=>"",
            writeConfig(){}, addWidget(type){return {type,writeConfig(){},reloadConfig(){}}}
        }));
        const panelById = id=>panels[id];
        """
        script += _apply_script(preset({"widgets": []}, "top"), [0, 1, 2])
        script += "console.log(JSON.stringify(panels.map(p=>p.length)))"
        result = subprocess.check_output(["node", "-e", script])
        self.assertEqual(json.loads(result), [1772, 2469, 1772])
