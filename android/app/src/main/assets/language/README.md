# VISPA language resources

Production offline Hunspell dictionaries for VISPA Language Services.

## Layout

```
assets/language/
  en-GB/
    en_GB.aff
    en_GB.dic
    ATTRIBUTION.json
    README_en_GB-ise.txt
  fr-FR/
    fr_FR.aff
    fr_FR.dic
    ATTRIBUTION.json
    README_dict_fr.txt
  THIRD_PARTY_NOTICES.md
  README.md
```

## Resolution

- Default: upward search for `assets/language/` (same pattern as `assets/icons/`)
- Override: `VISPA_LANGUAGE_ROOT` environment variable (used by smoke tests)

## Production sources

| Locale | Variant | Version | Upstream |
|--------|---------|---------|----------|
| en-GB | British -ise | 2026.02.25 | ESDB / SCOWL via wordlist.aspell.net |
| fr-FR | Classique | 7.7 | Grammalecte / Dicollecte |

See `ATTRIBUTION.json` in each locale folder and `THIRD_PARTY_NOTICES.md` for
licence and provenance details.

## Smoke-test fixtures

Deterministic synthetic dictionaries live under `smoke/fixtures/language/` and are
used by `smoke/qa_language_service_m15a.py`.
