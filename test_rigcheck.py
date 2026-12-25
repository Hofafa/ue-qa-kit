import json
import unittest
from pathlib import Path
from rigcheck import check


class RigTests(unittest.TestCase):
    def setUp(self):
        self.rows = json.loads(Path("sample.json").read_text())["assets"]
        self.rules = json.loads(Path("rules.json").read_text())

    def test_valid(self):
        self.assertEqual(check(self.rows, self.rules), [])

    def test_bad_lengths(self):
        for value in (0, -1, "NaN", "inf", None, True, ""):
            self.rows["SampleWalk"]["SequenceLength"] = value
            self.assertEqual(check(self.rows, self.rules), ["group[0].clips[0]: invalid duration"])

    def test_private_names(self):
        self.rows["SampleWalk"]["Skeleton"] = "PrivateRig"
        self.assertEqual(check(self.rows, self.rules), ["group[0].clips[0]: different skeleton reference"])

    def test_missing(self):
        self.assertEqual(len(check({}, self.rules)), 2)

    def test_invalid_rules(self):
        for rules in ([], [{}], [{"mesh":"a","clips":[]}]):
            with self.assertRaises(ValueError):
                check(self.rows, rules)

    def test_wrong_type(self):
        self.rows["SampleBody"]["type"] = "StaticMesh"
        self.assertIn("unexpected asset type", check(self.rows, self.rules)[0])
