import copy
import json
import pathlib
import unittest

from nakshgate import audit, roman_urdu_summary

ROOT = pathlib.Path(__file__).parent


def load(name):
    return json.loads((ROOT / "examples" / name).read_text(encoding="utf-8"))


def codes(findings):
    return {f["code"] for f in findings}


class NakshGateTests(unittest.TestCase):
    def test_good_manifest_is_clean(self):
        self.assertEqual(audit(load("good-manifest.json")), [])

    def test_risky_manifest_flags_direction(self):
        found = codes(audit(load("risky-manifest.json")))
        self.assertIn("wrong-direction", found)

    def test_risky_manifest_flags_missing_translation(self):
        found = codes(audit(load("risky-manifest.json")))
        self.assertIn("missing-translation", found)

    def test_risky_manifest_flags_placeholder_mismatch(self):
        found = codes(audit(load("risky-manifest.json")))
        self.assertIn("placeholder-mismatch", found)

    def test_risky_manifest_flags_script_mismatch(self):
        found = codes(audit(load("risky-manifest.json")))
        self.assertIn("urdu-not-urdu-script", found)
        self.assertIn("roman-urdu-converted", found)

    def test_risky_manifest_flags_layout_and_alt(self):
        found = codes(audit(load("risky-manifest.json")))
        self.assertIn("nastaliq-line-height", found)
        self.assertIn("no-logical-properties", found)
        self.assertIn("missing-alt-text", found)
        self.assertIn("duplicate-key", found)

    def test_english_only_manifest_is_flagged(self):
        manifest = load("good-manifest.json")
        manifest["locales"] = ["en"]
        self.assertIn("no-local-locale", codes(audit(manifest)))

    def test_missing_direction_is_flagged(self):
        manifest = load("good-manifest.json")
        del manifest["directions"]["ur"]
        self.assertIn("missing-direction", codes(audit(manifest)))

    def test_decorative_image_needs_no_alt(self):
        manifest = load("good-manifest.json")
        manifest["screens"][0]["images"] = [{"src": "divider.png", "decorative": True}]
        self.assertEqual(audit(manifest), [])

    def test_secret_looking_string_is_flagged(self):
        manifest = copy.deepcopy(load("good-manifest.json"))
        manifest["screens"][0]["strings"][0]["en"] = "api_key=abc123"
        self.assertIn("secret-looking-string", codes(audit(manifest)))

    def test_non_object_manifest(self):
        self.assertEqual(audit([])[0]["code"], "not-an-object")

    def test_roman_urdu_summary(self):
        self.assertIn("Sab theek hai", roman_urdu_summary([]))
        self.assertIn("maslay", roman_urdu_summary(audit(load("risky-manifest.json"))))


if __name__ == "__main__":
    unittest.main()
