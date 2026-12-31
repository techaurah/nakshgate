# NakshGate

A read-only auditor for agent-generated interface copy, built by [TechAura](https://techaurah.com).

Coding agents now write whole screens, and design skills teach them to polish and harden those screens. South Asian locales still slip through: Urdu named only inside a generic Arabic-script list, Hindi missing, Roman Urdu missing entirely, even though millions of users type Roman Urdu every day. NakshGate (naksh means design or pattern) checks a UI copy manifest before a screen ships, in the scripts users actually read.

It is original TechAura code, standard library Python only, no network calls, and it never renders or touches a live page. It audits the copy manifest, not the website.

## Usage

```bash
python nakshgate.py examples/good-manifest.json --fail-on high
python nakshgate.py examples/risky-manifest.json --json
```

Exit code is 1 when `--fail-on` is set and a finding at or above that severity exists, so it drops straight into CI as a preflight gate.

## What it checks

- Locales declared, with at least one of Urdu, Hindi or Roman Urdu alongside English
- Direction per locale: Urdu is RTL, Hindi is LTR, Roman Urdu (ur-Latn) is LTR and must not be forced RTL or converted to Urdu script
- Every string present in every declared locale, placeholders like `{name}` surviving translation
- Script honesty: text labelled Urdu contains Urdu script, text labelled Hindi contains Devanagari
- Layout readiness: Nastaliq line height at least 1.8 so ascenders do not clip, Devanagari line height, CSS logical properties for RTL mirroring, bidi isolation for embedded English, numbers and phone numbers
- Image alt text in every declared locale, decorative images exempt
- Duplicate string keys and secret-looking strings kept out of UI copy

Every run ends with a Roman Urdu summary line.

## Why

Trending design skills for coding agents already cover RTL logical properties, accessibility and Arabic-script specifics in depth. The gap is depth for South Asia: no Nastaliq line-height guidance, no Devanagari guidance, and no Roman Urdu at all. A small business owner in Bahawalpur or Lahore who chats in Roman Urdu should get a booking screen in Roman Urdu too, not English only or a forced script conversion. NakshGate is a small, honest step in that direction: check the copy, in the user script, before anything ships.

## Tests

```bash
python -m unittest -v
```

CI runs on Ubuntu and Windows with Python 3.10 and 3.12.

## Licence

MIT. See [LICENSE](LICENSE).
