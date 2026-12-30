"""Keep the editable module and local instructions usable on a new checkout."""
import json
import re
import unittest

from server.store import ROOT,DEFAULT
from tools.death_house import module
from server.render import MODES
from server.tools import METHODS

class Sources(unittest.TestCase):
    def test_adventure_matches_authoring_source(self):
        self.assertEqual(DEFAULT.read_text(encoding="utf-8"),json.dumps(module,ensure_ascii=False,indent=2)+"\n")
        self.assertEqual(set(MODES),set(METHODS["frame"][1]["mode"]["enum"]))

    def test_links(self):
        files=[ROOT/"AGENTS.md",ROOT/"README.md",*ROOT.glob("skills/*/SKILL.md"),*ROOT.glob("docs/*.md")]
        for file in files:
            for ref in re.findall(r"\]\(([^)]+)\)",file.read_text(encoding="utf-8")):
                if ref.startswith(("http://","https://","#")):
                    continue
                path=(file.parent/ref.split("#")[0]).resolve()
                self.assertTrue(path.is_relative_to(ROOT) and path.exists(),f"{file.name} → {ref}")

    def test_sample_json(self):
        for f in (ROOT/"examples").glob("*.json"):
            self.assertIsInstance(json.loads(f.read_text(encoding="utf-8")),list)
        doc=(ROOT/"docs/protocol.md").read_text(encoding="utf-8")
        for example in re.findall(r"```json\n(.*?)\n```",doc,re.DOTALL):
            self.assertTrue(json.loads(example))
