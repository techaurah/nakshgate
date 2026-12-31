#!/usr/bin/env python3
"""NakshGate: audit agent-generated interface copy for South Asian locales.

Read-only, standard library only, no network calls. It checks a UI copy
manifest before a coding agent ships a screen: are Urdu (ur, RTL, Nastaliq),
Hindi (hi, LTR, Devanagari) and Roman Urdu (ur-Latn, LTR) strings present,
do placeholders survive translation, is direction declared correctly, and
do images carry alt text in the same locales?
"""
import argparse
import json
import re
import sys

SEVERITY_ORDER = {"low": 1, "medium": 2, "high": 3}
# locale -> (expected direction, script name)
LOCALES = {
    "en": ("ltr", "Latin"),
    "ur": ("rtl", "Nastaliq"),
    "hi": ("ltr", "Devanagari"),
    "ur-latn": ("ltr", "Latin"),
    "roman-urdu": ("ltr", "Latin"),
    "hi-latn": ("ltr", "Latin"),
}
LOCAL_LOCALES = {"ur", "hi", "ur-latn", "roman-urdu", "hi-latn"}
PLACEHOLDER = re.compile(r"\{([A-Za-z0-9_]+)\}")
URDU_SCRIPT = re.compile(r"[\u0600-\u06FF]")
DEVANAGARI = re.compile(r"[\u0900-\u097F]")
SECRET_PATTERNS = [
    re.compile(r"(?i)(api[_-]?key|password|secret|token)\s*[:=]\s*\S+"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bghp_[A-Za-z0-9]{20,}\b"),
]


def finding(code, severity, message):
    return {"code": code, "severity": severity, "message": message}


def _text(value):
    return value.strip() if isinstance(value, str) else ""


def _list(value):
    return value if isinstance(value, list) else []


def _norm_locale(value):
    return _text(value).lower().replace("_", "-")


def audit(manifest):
    findings = []
    if not isinstance(manifest, dict):
        return [finding("not-an-object", "high", "UI copy manifest must be a JSON object.")]

    if not _text(manifest.get("project")):
        findings.append(finding("missing-project", "medium",
                                "No project name to tie this manifest to a screen set."))

    declared = [_norm_locale(x) for x in _list(manifest.get("locales"))]
    if not declared:
        findings.append(finding("missing-locales", "high",
                                "No locales declared; an agent cannot harden copy it has not named."))
    for locale in declared:
        if locale not in LOCALES:
            findings.append(finding("unknown-locale", "low",
                                    f"Locale {locale!r} is not a recognised code here."))
    if declared and not (set(declared) & LOCAL_LOCALES):
        findings.append(finding("no-local-locale", "medium",
                                "No Urdu, Hindi or Roman Urdu locale declared; "
                                "South Asian users get English only."))

    directions = manifest.get("directions") if isinstance(manifest.get("directions"), dict) else {}
    for locale in declared:
        if locale not in LOCALES:
            continue
        expected = LOCALES[locale][0]
        got = _text(directions.get(locale)).lower()
        if not got:
            findings.append(finding("missing-direction", "medium",
                                    f"No direction declared for {locale!r}; expected {expected!r}."))
        elif got != expected:
            findings.append(finding("wrong-direction", "high",
                                    f"Locale {locale!r} is declared {got!r} but must be {expected!r}; "
                                    "Roman Urdu is LTR and must not be forced RTL."))

    layout = manifest.get("layout") if isinstance(manifest.get("layout"), dict) else {}
    if "ur" in declared:
        line_height = layout.get("nastaliq_line_height")
        if not isinstance(line_height, (int, float)) or line_height < 1.8:
            findings.append(finding("nastaliq-line-height", "medium",
                                    "Urdu Nastaliq needs generous line height (at least 1.8) "
                                    "or ascenders and descenders clip."))
        if layout.get("logical_properties") is not True:
            findings.append(finding("no-logical-properties", "medium",
                                    "layout.logical_properties is not true; use margin-inline-start "
                                    "style properties so RTL mirrors without a second stylesheet."))
        if layout.get("bidi_isolation") is not True:
            findings.append(finding("no-bidi-isolation", "low",
                                    "layout.bidi_isolation is not true; isolate embedded English, "
                                    "numbers and phone numbers inside Urdu strings."))
    if "hi" in declared and layout.get("devanagari_line_height") is not None:
        value = layout.get("devanagari_line_height")
        if not isinstance(value, (int, float)) or value < 1.4:
            findings.append(finding("devanagari-line-height", "low",
                                    "Devanagari matras clip under tight line height; use at least 1.4."))

    screens = _list(manifest.get("screens"))
    if not screens:
        findings.append(finding("missing-screens", "high", "No screens in the manifest."))
    for screen in screens:
        if not isinstance(screen, dict):
            findings.append(finding("screen-not-object", "medium", "Each screen must be an object."))
            continue
        name = _text(screen.get("name")) or "<unnamed>"
        strings = _list(screen.get("strings"))
        if not strings:
            findings.append(finding("screen-no-strings", "medium",
                                    f"Screen {name!r} has no strings to audit."))
        seen_keys = set()
        for item in strings:
            if not isinstance(item, dict):
                continue
            key = _text(item.get("key")) or "<no-key>"
            if key in seen_keys:
                findings.append(finding("duplicate-key", "medium",
                                        f"Screen {name!r} repeats string key {key!r}."))
            seen_keys.add(key)
            base = _text(item.get("en"))
            base_placeholders = set(PLACEHOLDER.findall(base))
            for locale in declared:
                value = _text(item.get(locale))
                if not value:
                    findings.append(finding("missing-translation", "high",
                                            f"Screen {name!r} string {key!r} has no {locale!r} text."))
                    continue
                if set(PLACEHOLDER.findall(value)) != base_placeholders:
                    findings.append(finding("placeholder-mismatch", "high",
                                            f"Screen {name!r} string {key!r} locale {locale!r} "
                                            "placeholders do not match the English string."))
                if locale == "ur" and not URDU_SCRIPT.search(value):
                    findings.append(finding("urdu-not-urdu-script", "medium",
                                            f"Screen {name!r} string {key!r} is labelled ur but "
                                            "contains no Urdu script characters."))
                if locale == "hi" and not DEVANAGARI.search(value):
                    findings.append(finding("hindi-not-devanagari", "medium",
                                            f"Screen {name!r} string {key!r} is labelled hi but "
                                            "contains no Devanagari characters."))
                if locale in ("ur-latn", "roman-urdu") and URDU_SCRIPT.search(value):
                    findings.append(finding("roman-urdu-converted", "medium",
                                            f"Screen {name!r} string {key!r} is Roman Urdu but was "
                                            "converted to Urdu script; keep the script the user chose."))
        for image in _list(screen.get("images")):
            if not isinstance(image, dict) or image.get("decorative") is True:
                continue
            src = _text(image.get("src")) or "<no-src>"
            alt = image.get("alt") if isinstance(image.get("alt"), dict) else {}
            for locale in declared:
                if not _text(alt.get(locale)):
                    findings.append(finding("missing-alt-text", "medium",
                                            f"Screen {name!r} image {src!r} has no {locale!r} alt text."))

    blob = json.dumps(manifest, ensure_ascii=False)
    for pattern in SECRET_PATTERNS:
        if pattern.search(blob):
            findings.append(finding("secret-looking-string", "high",
                                    "Manifest contains a secret-looking string; keep credentials out of UI copy."))
            break
    return findings


def roman_urdu_summary(findings):
    high = sum(1 for f in findings if f["severity"] == "high")
    if not findings:
        return "Sab theek hai: Urdu, Hindi aur Roman Urdu copy, direction aur alt text mukammal hain."
    return (f"Kul {len(findings)} maslay milay, jin mein {high} high severity hain. "
            "Screen ship karne se pehle inhein theek karein.")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Audit a UI copy manifest for Urdu, Hindi and Roman Urdu readiness.")
    parser.add_argument("manifest", help="Path to UI copy manifest JSON")
    parser.add_argument("--fail-on", choices=["low", "medium", "high"], default=None,
                        help="Exit 1 if any finding is at or above this severity")
    parser.add_argument("--json", action="store_true", help="Print findings as JSON")
    args = parser.parse_args(argv)
    with open(args.manifest, encoding="utf-8") as fh:
        manifest = json.load(fh)
    findings = audit(manifest)
    if args.json:
        print(json.dumps({"findings": findings,
                          "roman_urdu_summary": roman_urdu_summary(findings)},
                         indent=2, ensure_ascii=False))
    else:
        for item in findings:
            print(f"[{item['severity']}] {item['code']}: {item['message']}")
        print(roman_urdu_summary(findings))
    if args.fail_on:
        threshold = SEVERITY_ORDER[args.fail_on]
        if any(SEVERITY_ORDER[f["severity"]] >= threshold for f in findings):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
