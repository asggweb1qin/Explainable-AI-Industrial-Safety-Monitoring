"""Static checks for offline icon assets, explicit targets and safe fallback."""
import ast
import base64
from pathlib import Path
import re
import unittest
import xml.etree.ElementTree as ET
import ui_style as ui

class SidebarIconTests(unittest.TestCase):
    def test_all_route_icons_are_valid_local_svg(self):
        tree=ast.parse(Path(__file__).with_name("app.py").read_text(encoding="utf-8"))
        icons=next(ast.literal_eval(node.value) for node in tree.body
                   if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="NAV_ICONS" for t in node.targets))
        self.assertEqual(len(icons),6)
        for name in icons.values():
            self.assertIn(".st-key-cp2_nav_icon_"+name+" button::before",ui.CSS)
            for color in ("#b5c9da","#83d7d3"):
                data=re.search(r'base64,([^"]+)',ui._icon_image(name,color)).group(1)
                root=ET.fromstring(base64.b64decode(data))
                self.assertEqual(root.tag,"{http://www.w3.org/2000/svg}svg")
                self.assertEqual(root.attrib["stroke"],color)
                self.assertTrue(list(root))

    def test_icon_rules_do_not_have_unmasked_solid_fill(self):
        self.assertNotIn('background:currentColor;-webkit-mask-size',ui.CSS)
        self.assertIn('background-color:transparent!important;background-image:',ui.CSS)
        self.assertIn('No generic solid pseudo-element',ui.CSS)
        self.assertIn('.st-key-cp2_nav_Overview button::before',ui.CSS)

    def test_toggle_and_named_container_present(self):
        source=Path(__file__).with_name("app.py").read_text(encoding="utf-8")
        self.assertIn('st.sidebar.toggle("Auto Refresh"',source)
        self.assertIn('st.container(key="cp2_nav_icon_"+NAV_ICONS[route])',source)
        self.assertNotIn('st.sidebar.checkbox("Auto Refresh"',source)

if __name__=="__main__":
    unittest.main()
