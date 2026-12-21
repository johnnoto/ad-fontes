"""Offline tests for historical Greek translation attachment."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "build"))
from corpus_greek import TOK
from usage_translations import attach_translations, load_translations, missing_examples, restored_quote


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

    def test_self_closing_lemma_preserves_next_word(self):
        xml = ('<t p="11.86" o="l"><f>τὴν</f><l i="1"/></t>'
               '<t p="11.86" o="n"><f>ζωὴν</f><l i="2"><l1>ζωή</l1></l></t>')
        self.assertEqual([(m[3], m[4]) for m in TOK.finditer(xml)],
                         [("τὴν", None), ("ζωὴν", "<l1>ζωή</l1>")])

    def test_restored_homer_targets_in_reader_and_export(self):
        urn = "urn:cts:greekLit:tlg0012.tlg002.perseus-grc2"
        old = ("ἦλθε δʼ ἐπὶ ψυχὴ μητρὸς κατατεθνηυίης , Αὐτολύκου θυγάτηρ "
               "μεγαλήτορος , *τὴν κατέλειπον ἰὼν εἰς Ἴλιον ἱρήν .")
        ref, greek = restored_quote(urn, "11.86", old)
        self.assertIn("Ἀντίκλεια , τὴν *ζωὴν", greek)
        self.assertEqual(restored_quote(urn, ref, greek), (ref, greek))
        data = {"works": {urn: "Odyssey"}, "words": {"G2222": {"x": {
            "tlg0012": [[urn, "11.86", old]]}}}}
        with tempfile.TemporaryDirectory() as empty:
            self.assertEqual(next(missing_examples(data, empty))["greek"], greek)
        self.assertEqual(attach_translations(data), (1, 1))
        row = data["words"]["G2222"]["x"]["tlg0012"][0]
        self.assertEqual(row[2], greek)
        self.assertIn("**alive**", row[3])

    def test_critical_lacuna_stars_are_not_target_markers(self):
        with tempfile.TemporaryDirectory() as directory:
            row = {"title": "De Josepho", "ref": "67",
                   "greek": "οὐκ *ἀγνοεῖ ... καὶ * * * τὴν ἀρέσκειαν .",
                   "english": "He **is well aware** ... and … the satisfaction."}
            (Path(directory) / "test.jsonl").write_text(
                json.dumps(row, ensure_ascii=False), encoding="utf-8")
            self.assertEqual(len(load_translations(directory)), 1)

    def test_invalid_emphasis(self):
        with tempfile.TemporaryDirectory() as directory:
            row = {"title": "Genesis", "ref": "1", "greek": "*σφόδρα",
                   "english": "Very"}
            (Path(directory) / "test.jsonl").write_text(json.dumps(row), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_translations(directory)


if __name__ == "__main__":
    unittest.main()
