# Accord Bible Encyclopedia (ABE) — Full Fresh-Authored Edition

A brand-new, exhaustive, **100% freshly authored** (~17.5 million words, **0% 19th-century copy**), scholarly-grade, nuanced **Bible Encyclopedia** in English (with structured `bible-names v7` Chinese name & etymology metadata ready for future TC/SC localization), anchored exclusively to the **Accord Bible Translation (ABT)** and designed to serve as a single comprehensive replacement for legacy Bible dictionaries, encyclopedias, and `exlb3.data` (`exlbl`, `exlbli`, `exlbp`, `exlbt`), with verse-level mapping to the ABT versification.

> Companion datasets:
> - **[Accord Bible Infographics](https://github.com/accordbible/accord-bible-infographics)** — 350 trilingual verse-anchored infographics
> - **[Accord Bible Atlas](https://github.com/accordbible/accord-bible-atlas)** — 164 coordinate-verified 4K Bible maps
> - **[Accord Bible Parallels](https://github.com/accordbible/accord-bible-parallels)** — canonical parallels & harmonies
> - **[Accord Bible Promises](https://github.com/accordbible/accord-bible-promises)** — 157 topical verse collections

---

## Deliverables in This Repository

| File | Size | Rows | Description |
|---|---:|---:|---|
| [`ABE.tsv.zip`](./ABE.tsv.zip) | **44.81 MB** zipped · **140.19 MB** unzipped | **16,911** | Master encyclopedia dataset (structured metadata + complete uncapped scholarly HTML articles), zipped to stay under the GitHub 100 MB upload limit |
| [`ABE.data.zip`](./ABE.data.zip) | **46.55 MB** zipped · **153.38 MB** unzipped | **16,911** (`ABE`) / **18,858** (`ABE_INDEX`) | BibleMate-ready SQLite database with clickable `<ref onclick="bcv(...)">` Scripture links and `<ref onclick='searchEntry("ABE", "...")'>` cross-references, zipped to stay under the GitHub 100 MB upload limit |
| [`encyclopedia_index.tsv`](./encyclopedia_index.tsv) | **7.17 MB** | **16,911** | Master English canonical topic & verse-lookup index with `References` (strict single-verse tuple lists) & `Passages` (compact ranges), aliases, v7 name data, GPS coordinates, and relationship counts |
| [`ABE-TC.tsv.zip`](./ABE-TC.tsv.zip) | **50.83 MB** zipped · **135.69 MB** unzipped | **16,911** | Master Traditional Chinese encyclopedia (`同心聖經百科全書`, 100% translated, verbatim **ABT-TC** quotes, v7 `ABT_TC` standardized names) |
| [`ABE-TC.data.zip`](./ABE-TC.data.zip) | **53.51 MB** zipped · **151.59 MB** unzipped | **16,911** (`ABE`) / **35,769** (`ABE_INDEX`) | BibleMate-ready Traditional Chinese SQLite database with Chinese `bcv(...)` labels, `searchEntry("ABE-TC", ...)` links, and TC/EN/alias lookup index |
| [`encyclopedia_index_tc.tsv`](./encyclopedia_index_tc.tsv) | **7.40 MB** | **16,911** | Master Traditional Chinese canonical topic & verse-lookup index (`Headword_TC`, `Headword_EN`, `Category_TC`, `References`, `Passages_TC`) |
| [`ABE-SC.tsv.zip`](./ABE-SC.tsv.zip) | **50.65 MB** zipped · **135.69 MB** unzipped | **16,911** | Master Simplified Chinese encyclopedia (`同心圣经百科全书`, converted from `ABE-TC` via OpenCC `t2s`, verbatim **ABT-SC** quotes, v7 `ABT_SC` standardized names) |
| [`ABE-SC.data.zip`](./ABE-SC.data.zip) | **53.31 MB** zipped · **151.59 MB** unzipped | **16,911** (`ABE`) / **35,769** (`ABE_INDEX`) | BibleMate-ready Simplified Chinese SQLite database with Simplified Chinese `bcv(...)` labels, `searchEntry("ABE-SC", ...)` links, and SC/EN/alias lookup index |
| [`encyclopedia_index_sc.tsv`](./encyclopedia_index_sc.tsv) | **7.40 MB** | **16,911** | Master Simplified Chinese canonical topic & verse-lookup index (`Headword_SC`, `Headword_EN`, `Category_SC`, `References`, `Passages_SC`) |
| [`SHA256SUMS.txt`](./SHA256SUMS.txt) | — | — | SHA-256 checksums for all nine deliverables above |

> **Unzipping:** the large deliverables are stored as zip archives. Extract before use:
>
> ```bash
> unzip ABE.tsv.zip        # -> ABE.tsv
> unzip ABE.data.zip       # -> ABE.data
> unzip ABE-TC.tsv.zip     # -> ABE-TC.tsv
> unzip ABE-TC.data.zip    # -> ABE-TC.data
> unzip ABE-SC.tsv.zip     # -> ABE-SC.tsv
> unzip ABE-SC.data.zip    # -> ABE-SC.data
> ```

---

## Integrated Source Corpora & Gap Coverage

1. **`bible-names` v7** (`word_name_map_master_v7.tsv` + `v7_additional_features/name_categories.tsv`) — **100.0% (`2,753 / 2,753`)** exact `ABT_EN` coverage; standardized v7 spellings used across headwords and article prose, with original Hebrew/Greek lexemes (`<heb>`/`<grk>`), transliterations, Strong's numbers, `meaning_EN`, `meaning_TC`, `ChineseName`, first occurrence, and occurrence counts.
2. **`exlb3.data`** — **Uncapped multi-site** `exlbl`/`exlbli` GPS coordinates (`1,294` geocoded entries), `exlbp` (3,119 people), and `exlbt` (`10,048` linked topical entries from `NAV`, `HIT`, `TCR`, `TOR`, `TOP`).
3. **`biblePeople.data`** (`PEOPLE` & `PEOPLERELATIONSHIP`) — **Uncapped multi-bearer** prosopographical disambiguation and typed family/social relationships (`1,389` entries, listing every distinct `BP` bearer sharing a name with zero truncation).
4. **`dictionary.data`** (14 dictionaries) & **`encyclopedia.data`** (`ISB`, `HAS`, `KIT`, `DCG`, `DAC`, + `8,558` biblically-filtered `MSC` entries excluding ~35,000 post-biblical church-history biographies) — used strictly as factual background dossiers for fresh modern rewriting (0% legacy copy).
5. **95 Modern Bible-Study Gap Topics** — beyond 19th-century reference works: archaeology & inscriptions (`Tel Dan Stele`, `Mesha Stele`, `Cyrus Cylinder`, `Ketef Hinnom Silver Scrolls`, `Siloam Inscription`, `Lachish Letters`, `Pilate Stone`, `Caiaphas Ossuary`, `Gallio Inscription`, `Ugarit`, `Qumran`), manuscripts & Second Temple studies (`Dead Sea Scrolls`, `Masoretic Text`, `Codex Sinaiticus`, `Codex Vaticanus`, `Aleppo Codex`, `Leningrad Codex`, `Papyrus P52`, `Second Temple Judaism`, `Targums`, `Pesher`, `Halakha`), hermeneutics & literary methods (`Biblical Theology`, `Covenant Theology`, `Redemptive History`, `Already and Not Yet`, `Synoptic Problem`, `New Perspective on Paul`, `Chiasm`, `Inclusio`, `Intertextuality`, `Grammatical-Historical Method`), and systematic/practical topics (`Imago Dei`, `Missio Dei`, `Union with Christ`, `Penal Substitution`, `Christus Victor`, `Spiritual Formation`, `Biblical Justice`, `Creation Care`, `Hospitality`, `Work and Vocation`, `Lament`).
6. **Accord Bible Translation (`refined.tsv`)** — 31,085 canonical verses used exclusively for all **137,604** embedded verbatim Scripture quotations.

---

## Depth & Fresh Authorship Statistics (0% Legacy Copy)

Every single one of the **16,911** entries was freshly authored across six scholarly sections (**Overview**, **Etymology & Linguistic Background**, **Historical, Cultural & Archaeological Context**, **Canonical & Theological Development**, **Scholarly Nuance & Interpretive Notes**, **Christological & Redemptive Significance**), plus **Quick Facts Infobox**, **Uncapped Biblical Bearers & Relationships**, **Key Scripture Passages (ABT)**, and **See Also**:

| Tier | Entries | Median Words | Mean Words | Min / Max Words |
|---|---:|---:|---:|---:|
| **Tier 1 (Flagship)** | 1,280 | **1,294** | **1,294** | 439 / 2,744 |
| **Tier 2 (Standard + v7 Names)** | 6,835 | **968** | **991** | 368 / 2,425 |
| **Tier 3 (Comprehensive Reference)** | 8,796 | **1,007** | **1,029** | 410 / 2,152 |
| **Total Freshly Authored** | **16,911** | — | — | **0% legacy copy** |

---

## Schemas

### `encyclopedia_index.tsv` (22 tab-separated columns)

`ID`, `Headword`, `Aliases`, `Category`, `Tier`, `SourceCount`, `Sources`, `Lexeme`, `Transliteration`, `Strongs`, `Meaning_EN`, `Meaning_TC`, `ChineseName`, `FirstOccurrence`, `Occurrences`, `ExlblIDs`, `Lat`, `Lng`, `PersonIDs`, `RelationshipCount`, **`References`**, and **`Passages`**:

- **`References`**: Strict sorted Python list of single `(Book, Chapter, Verse)` tuples (matching `promises.tsv` — **284,693** total single-verse lookup links across 16,890 entries for direct verse-to-topic app lookup).
- **`Passages`**: Compact human-readable verse ranges (e.g., `Gen 12:1-3; 15:6; Rom 4:1-25`).

### `ABE.tsv` (17 tab-separated columns)

`ID`, `Headword`, `Aliases`, `Category`, `Tier`, `AuthoredMode`, `WordCount`, `Lexeme`, `Transliteration`, `Strongs`, `Meaning_EN`, `Meaning_TC`, `ChineseName`, `Lat`, `Lng`, `KeyVerses`, `ContentHTML`.

### `ABE.data` (SQLite)

- **`ABE (path TEXT PRIMARY KEY, content TEXT)`**: Matches BibleMate's `encyclopedia.data` format (`ABE00001`–`ABE16911`).
- **`ABE_INDEX (path, headword, norm_key, is_alias, category, tier, lat, lng)`**: Indexed on `norm_key`, `headword`, and `category` (`18,858` searchable rows including legacy/KJV aliases).

---

## Automated Audit Verification ([`scripts/audit_abe_v2.py`](./scripts/audit_abe_v2.py)) — 100% PASS

- **Row Parity**: `encyclopedia_index.tsv` (16,911) == `ABE.tsv` (16,911) == `ABE.data` (16,911).
- **Fresh Authorship**: `16,911 / 16,911` (`Flagship: 1,280`, `Authored: 15,631`, `Pending: 0`).
- **`bible-names v7` `ABT_EN` Coverage**: `2,753 / 2,753` (`100.0%`, `missing=0`).
- **Index Verse Lookup (`References`)**: `284,693` single-verse tuples — **0 invalid** against `refined.tsv`.
- **HTML Scripture Links**: `85,494` `<ref onclick="bcv(...)">` links — **0 invalid** against `refined.tsv`.
- **Internal Cross-References**: `99,284` `<ref onclick='searchEntry("ABE", "...")'>` links — **0 broken**.
- **HTML Hygiene**: **0** empty entries.

### Reproducible Pipeline (in [`scripts/`](./scripts/))

- Step 1 (Index, Gap Topics & Dossiers): [`scripts/build_abe_v2_index.py`](./scripts/build_abe_v2_index.py)
- Step 2 (Resumable Full-Corpus Authoring Workflow): [`scripts/abe_author_workflow.py`](./scripts/abe_author_workflow.py) → checkpoint DB `scripts/abe_pipeline.sqlite`
- Step 3 (Final Assembler & Auditor): [`scripts/assemble_abe_v2.py`](./scripts/assemble_abe_v2.py) & [`scripts/audit_abe_v2.py`](./scripts/audit_abe_v2.py)
- Traditional Chinese Translation, Assembly & Audit (`ABE-TC`): [`scripts/abe_translate_tc_workflow.py`](./scripts/abe_translate_tc_workflow.py), [`scripts/assemble_abe_tc.py`](./scripts/assemble_abe_tc.py), [`scripts/audit_abe_tc.py`](./scripts/audit_abe_tc.py)
- Simplified Chinese Conversion & Audit (`ABE-SC` via OpenCC `t2s`): [`scripts/build_abe_sc.py`](./scripts/build_abe_sc.py), [`scripts/audit_abe_sc.py`](./scripts/audit_abe_sc.py)

---

### Traditional Chinese (`ABE-TC` / 同心聖經百科全書) Audit — 100% PASS

- **Row Parity**: `encyclopedia_index_tc.tsv` (16,911) == `ABE-TC.tsv` (16,911) == `ABE-TC.data` (16,911; `ABE_INDEX`: 35,769 TC + EN + alias rows).
- **100% Translated (`0` Pending)**: Tier 1 median **3,391** chars (mean 3,380, max 7,911); Tier 2 median **2,551** chars (mean 2,612); Tier 3 median **2,617** chars (mean 2,659).
- **`bible-names v7` `ABT_TC` Standardization**: `2,753 / 2,753` (`100.0%`, `mismatches=0`).
- **Verbatim ABT-TC Quotations**: `137,604` verbatim verse quotations across `16,890` entries.
- **HTML & Link Integrity**: `85,494` `<ref onclick="bcv(...)">` links (**0 invalid**), `99,015` `<ref onclick='searchEntry("ABE-TC", "...")'>` internal links (**0 broken**), **0** leftover English `searchEntry("ABE", ...)` links.

### Simplified Chinese (`ABE-SC` / 同心圣经百科全书) Audit — 100% PASS

- **Row Parity**: `encyclopedia_index_sc.tsv` (16,911) == `ABE-SC.tsv` (16,911) == `ABE-SC.data` (16,911; `ABE_INDEX`: 35,769 SC + EN + alias rows).
- **100% Converted via OpenCC `t2s` (`0` Pending)**: Tier 1 median **3,391** chars (mean 3,380, max 7,911); Tier 2 median **2,551** chars (mean 2,612); Tier 3 median **2,617** chars (mean 2,659).
- **`bible-names v7` `ABT_SC` Standardization**: `2,753 / 2,753` (`100.0%`, `mismatches=0`) vs. `t2s(ABT_TC)`.
- **Verbatim ABT-SC Quotations**: `16,890` entries with **ABT-SC** (`同心圣经译本（中文简体版）`) verse quotations.
- **HTML & Link Integrity**: `85,494` `<ref onclick="bcv(...)">` links (**0 invalid**), `99,015` `<ref onclick='searchEntry("ABE-SC", "...")'>` internal links (**0 broken**), **0** leftover `ABE-TC`/`ABE` links, **0** leftover `ABT-TC` labels, exact tag parity (`<heb>`: 2,505, `<grk>`: 426).

> **Note:** the scripts were run against local, non-bundled source databases
> (`exlb3.data`, `biblePeople.data`, `dictionary.data`, `encyclopedia.data`,
> `word_name_map_master_v7.tsv`, `refined.tsv`) and a large resumable
> checkpoint DB (`abe_pipeline.sqlite`, ~139 MB), and reference paths in the
> source build workspace. Regenerating the dataset therefore requires those
> sources; the committed zip archives and `encyclopedia_index.tsv` are the
> final, verified outputs.

---

## AccordBible App Optimization (`abe_index.sqlite`)

In **AccordBible** (Desktop, Web, and Mobile), `ABE.data`, `ABE-TC.data`, and `ABE-SC.data` are paired with a single unified runtime index — **`abe_index.sqlite`** (built by `accordbible/desktop/scripts/build_abe_index.py`) — which eliminates runtime dependencies on all five legacy databases (`dictionary.data`, `encyclopedia.data`, `exlb3.data`, `indexes2.sqlite`, and `biblePeople.data`, saving ~30+ MB compressed):

| Table in `abe_index.sqlite` | Rows | Sources & Purpose |
|---|---:|---|
| `entries` | 16,911 | Unified EN/TC/SC headwords (standardized to `bible-names v7`), categories, tiers, Strong's, cleaned coordinates, and crosswalk IDs |
| `aliases` | 61,708 | Normalized multilingual headwords, pre-v7 spellings, and legacy aliases |
| `legacy_map` | 7,914 | Complete `BP*`, `BL*`, and Strong's (`H*`/`G*`) → `ABE*` crosswalk |
| `verse_index` | 288,047 | Single-verse reverse index merged from `encyclopedia_index.tsv` + `word_name_map_master_v7.tsv` |
| `locations` | 1,294 | Clean numeric `(lat, lng)` + v7 EN/TC/SC names keyed by `abe_id` — powers **Maps** & **Journey** directly |
| `people` / `people_occurrences` / `people_relationships` | 3,086 / 45,069 / 12,099 | Disambiguated historical individuals (100% of named people — 3,072 — linked to `abe_id`, v7 spellings) powering **Relationships (Family Tree)** and **Scope People Graphs** |
| `curated_topics` / `curated_topic_verses` | 60 / 600 | Guided trilingual topical studies from `04_topical_index` (6 domains, 180 cross-topic links, direct `Infographics` & `Atlas` visual links) powering the **`Topics`** mode and **Passage-sync topic chips** in `EncyclopediaTool.vue` |

- **Runtime Scripture Linking**: AccordBible parses inline Scripture references at read time (`linkABEContent`), keeping `ABE*.data` compact while ensuring every verse citation in article prose is clickable.

## Credits

Curated and directed by [Eliran Wong](https://github.com/eliranwong) (黃以樂牧師), assisted by multiple AI models across fresh authoring, data consolidation, auditing, and documentation.

## License

You may freely distribute this edition **digitally** with proper credit and attribution under the license below. For **printed publishing** (or commercial use), please contact [Eliran Wong](https://github.com/eliranwong) at <support@accordbible.org> for permission.

<a href="https://github.com/accordbible/accord-bible-encyclopedia">Accord Bible Encyclopedia</a> © 2027 by <a href="https://accordbible.org">AccordBible.org</a> is licensed under <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/">Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International</a><img src="https://mirrors.creativecommons.org/presskit/icons/cc.svg" alt="" style="max-width: 1em;max-height:1em;margin-left: .2em;"><img src="https://mirrors.creativecommons.org/presskit/icons/by.svg" alt="" style="max-width: 1em;max-height:1em;margin-left: .2em;"><img src="https://mirrors.creativecommons.org/presskit/icons/nc.svg" alt="" style="max-width: 1em;max-height:1em;margin-left: .2em;"><img src="https://mirrors.creativecommons.org/presskit/icons/sa.svg" alt="" style="max-width: 1em;max-height:1em;margin-left: .2em;">
