"""Offline tests for historical Greek translation attachment."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "build"))
from usage_translations import attach_translations, load_translations, missing_examples


class UsageTranslationsTest(unittest.TestCase):
    def test_exact_marked_occurrence_and_missing(self):
        urn = "urn:cts:greekLit:test"
        data = {"works": {urn: "Genesis"}, "words": {"G4970": {"x": {"a": [
            [urn, "30.43", "καὶ *σφόδρα σφόδρα ."],
            [urn, "30.43", "καὶ σφόδρα *σφόδρα ."],
            [urn, "30.44", "καὶ *σφόδρα σφόδρα ."],
        ]}}}}
        row = {"urn": urn, "title": "Genesis", "ref": "30.43",
               "greek": "καὶ *σφόδρα σφόδρα.", "english": "And **very**, very."}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.jsonl"
            path.write_text(json.dumps(row, ensure_ascii=False), encoding="utf-8")
            self.assertEqual(attach_translations(data, directory), (1, 3))
            self.assertEqual(data["words"]["G4970"]["x"]["a"][0][3], row["english"])
            self.assertEqual(len(list(missing_examples(data, directory))), 2)

    def test_invalid_emphasis(self):
        with tempfile.TemporaryDirectory() as directory:
            row = {"title": "Genesis", "ref": "1", "greek": "*σφόδρα",
                   "english": "Very"}
            (Path(directory) / "test.jsonl").write_text(json.dumps(row), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_translations(directory)


if __name__ == "__main__":
    unittest.main()
