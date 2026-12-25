# VISPA Language Resources — Third-Party Notices

This file summarizes third-party components bundled for VISPA Language Services.
It does **not** replace the original upstream licence texts. Full notices are
retained alongside the bundled dictionary files in each locale directory.

---

## 1. spylls (runtime spell-check engine)

| Field | Value |
|-------|-------|
| Component | spylls |
| Version | 0.1.7 |
| Purpose | Hunspell-compatible pure-Python offline spell-check engine |
| Licence | MPL-2.0 (per PyPI / upstream metadata) |
| Upstream | https://github.com/zverok/spylls |
| Bundled in repo | Python dependency via `requirements.txt` (not under `assets/language/`) |

---

## 2. English ESDB / SCOWL Hunspell dictionary (en-GB)

| Field | Value |
|-------|-------|
| Component | en_GB-ise Hunspell dictionary |
| Version | 2026.02.25 |
| Purpose | British English (-ise) production spell-check word list |
| Upstream project | SCOWL / English Speller Dictionaries (ESDB) |
| Source page | https://wordlist.aspell.net/dicts/ |
| Source archive | https://github.com/en-wl/wordlist/releases/download/rel-2026.02.25/hunspell-en_GB-ise-2026.02.25.zip |
| Bundled files | `assets/language/en-GB/en_GB.aff`, `en_GB.dic` |
| Full upstream notice | `assets/language/en-GB/README_en_GB-ise.txt` |
| Attribution metadata | `assets/language/en-GB/ATTRIBUTION.json` |

Upstream permission notice (SCOWL word lists) includes:

> Permission to use, copy, modify, distribute, and sell any part of SCOWLv2, or
> word lists created from it, is hereby granted without fee, provided that the
> above copyright notice appears in all copies and that both the above copyright
> notice and this notice appear in supporting documentation.

The affix (`.aff`) file carries separate Geoff Kuenning BSD-style terms reproduced
in `README_en_GB-ise.txt`.

---

## 3. French Grammalecte / Dicollecte Hunspell dictionary (fr-FR)

| Field | Value |
|-------|-------|
| Component | Dictionnaire orthographique français “Classique” |
| Version | 7.7 |
| Purpose | Conventional French production spell-check word list |
| Upstream project | Grammalecte / Dicollecte |
| Source page | https://www.grammalecte.net/ |
| Source archive | https://www.grammalecte.net/dic/hunspell-french-dictionaries-v7.7.zip |
| Variant selected | Classique (`fr-classique.aff` / `fr-classique.dic`) |
| Bundled files | `assets/language/fr-FR/fr_FR.aff`, `fr_FR.dic` |
| Full upstream notice | `assets/language/fr-FR/README_dict_fr.txt` |
| Attribution metadata | `assets/language/fr-FR/ATTRIBUTION.json` |

Upstream licence: **Mozilla Public License 2.0** — see `README_dict_fr.txt` and
the header of `fr_FR.aff`.

---

## Smoke-test fixtures

Synthetic `.aff` / `.dic` files under `smoke/fixtures/language/` are VISPA-authored
test data for automated smoke tests only. They are not linguistic products and
must not be treated as production dictionaries.
