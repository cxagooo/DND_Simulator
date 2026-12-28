import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from generator.generate import DEFAULTS, EXAMPLE, ROOT, parse_scene


class SceneTests(unittest.TestCase):
    def test_example_and_audit(self):
        source = EXAMPLE.read_text(encoding="utf-8")
        scene = parse_scene(source)
        self.assertEqual(scene["version"], 1)
        self.assertEqual(scene["name"], "雾渡桥")
        self.assertEqual(scene["seed"], 42)
        self.assertEqual(scene["unit"], "m")
        self.assertEqual(scene["source_text"], source)
        expected = dict(span=24.384, width=4.8768, height=4.572, gate_side="east",
                        gate_open=True, walkway_intact=True)
        for field, value in expected.items():
            self.assertEqual(scene[field], value)
            self.assertEqual(scene["sources"][field]["kind"], "text")
            self.assertTrue(scene["sources"][field]["evidence"])

    def test_original_description_with_defaults(self):
        scene = parse_scene("过河石桥的桥面高出下层木栈道 15 英尺。东桥头有闸门。"
                            "两岸各有石阶下到桥下，栈道从桥下连通河岸。")
        for key in DEFAULTS:
            self.assertEqual(scene[key], DEFAULTS[key])
            kind = "text" if key in ("height", "gate_side") else "default"
            self.assertEqual(scene["sources"][key]["kind"], kind)

    def test_units_and_word_order(self):
        variants = [
            "桥长三十米，宽六米，桥面比下层木栈道高四点五米。",
            "石桥长３０米宽６米高差４．５米",
            "石桥 30 m 长 6 m 宽 4.5 m 高",
            "石桥，跨度约为30公尺，桥面宽度6m，桥面离下层木栈道4.5米。",
            "石桥全长30米，宽6米，木栈道比桥面低4.5米。石桥边的岗亭宽2米。",
        ]
        for text in variants:
            with self.subTest(text):
                scene = parse_scene(text)
                self.assertEqual((scene["span"], scene["width"], scene["height"]),
                                 (30, 6, 4.5))
        for text in ("石桥长八十英尺，宽十六英尺，高差十五英尺。",
                     "雾渡桥 80ft长 16FT宽 15ft高", "石桥长80英尺宽16英尺高差15英尺"):
            with self.subTest(text):
                scene = parse_scene(text)
                for key in ("span", "width", "height"):
                    self.assertEqual(scene[key], DEFAULTS[key])
                    self.assertEqual(scene["sources"][key]["kind"], "text")

    def test_configuration(self):
        for text in ("石桥西岸有一道关闭的闸门，栈道已断。",
                     "石桥。闸门设在西桥头，初始关闭。栈道被毁。",
                     "石桥。西岸有一座岗亭和一道铁闸门，默认关闭。栈道无法通行。",
                     "雾渡桥，闸门位于桥的西端，闸门已落下。木栈道已经被冲毁。",
                     "雾渡桥。西桥头闸门关闭，栈道已拆。"):
            with self.subTest(text):
                scene = parse_scene(text, seed=7)
                self.assertEqual(scene["gate_side"], "west")
                self.assertIs(scene["gate_open"], False)
                self.assertIs(scene["walkway_intact"], False)
                self.assertEqual(scene["seed"], 7)

    def test_boundaries_and_consistent_evidence(self):
        for text in ("石桥长20米，宽4米，落差3.5米", "石桥长40米，宽7米，高6米"):
            parse_scene(text, seed=0)
        scene = parse_scene("石桥长80英尺，跨度为24.384米。")
        self.assertEqual(len(scene["sources"]["span"]["evidence"]), 2)

    def test_conflicts(self):
        for text in ("桥长80英尺，桥长30米", "石桥西端有铁闸，东桥头有闸门",
                     "石桥闸门打开，闸门关闭", "石桥下栈道断裂，栈道完好"):
            with self.subTest(text), self.assertRaisesRegex(ValueError, "冲突"):
                parse_scene(text)

    def test_invalid(self):
        for text in ("", "山顶有古堡", "石桥长3米", "石桥宽8米", "石桥高3米",
                     "石桥宽-1米", "石桥全长80", "石桥长85码", "石桥横跨南北两岸",
                     "石桥没有闸门", "两座石桥", "石桥南桥头有闸门", "石桥两岸各有一道闸门"):
            with self.subTest(text), self.assertRaises(ValueError):
                parse_scene(text)
        for seed in (-1, 2**31, "17", True):
            with self.subTest(seed), self.assertRaises(ValueError):
                parse_scene("石桥", seed=seed)


class CliTests(unittest.TestCase):
    def test_output_determinism_and_failure_preserves_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "剧本.txt"
            output = Path(tmp) / "maps" / "场景.json"
            command = [sys.executable, str(ROOT / "generator" / "generate.py"),
                       str(source), "-o", str(output), "--seed", "19"]

            def run():
                return subprocess.run(command, cwd=tmp, capture_output=True, text=True)

            source.write_text("石桥长 31 米。西端闸门关闭。", encoding="utf-8-sig")
            result = run()
            self.assertEqual(result.returncode, 0, result.stderr)
            original = output.read_bytes()
            self.assertEqual(json.loads(original)["seed"], 19)
            self.assertEqual(json.loads(original)["span"], 31)
            self.assertEqual(run().returncode, 0)
            self.assertEqual(output.read_bytes(), original)

            source.write_text("石桥长 301 米。", encoding="utf-8")
            result = run()
            self.assertEqual(result.returncode, 2)
            self.assertIn("超出模板范围", result.stderr)
            self.assertEqual(output.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
