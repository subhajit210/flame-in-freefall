# Technical Overview

This document describes the code structure, data model and algorithms. Each module has a single responsibility, and none
exceeds about 200 lines.

## Data flow

```
data/investigations.json ──┐
                           ├──> flame/data.py: load_dataset() ──> investigation records
data/resources/*.csv ──────┘       uses flame/importer.py
                                     PSI tables -> test rows -> measured condition ranges

records ──> flame/ranking.py     rank(), coverage_gaps()       -> Rank, Atmosphere gaps views
        ──> flame/search.py      BM25 + LSA, fused by RRF      -> Ask view (retrieval)
        ──> flame/assistant.py   Gemini answer + citation check, or extractive fallback
app.py: Streamlit interface that calls the modules above
```

## Modules

| File | Responsibility | Main functions |
|---|---|---|
| `app.py` | User interface: sidebar controls and three views (Rank, Atmosphere gaps, Ask). Contains no analysis logic. | — |
| `flame/data.py` | Loads and validates the JSON datasets; flattens records into a DataFrame; builds each record's searchable text. | `load_dataset`, `validate`, `to_dataframe`, `record_text` |
| `flame/importer.py` | Reads the CSV tables in `data/resources/`, maps column names, converts units, merges test rows into records. | `load_resources`, `match_columns`, `merge_tests` |
| `flame/search.py` | BM25 and LSA retrieval over the records, combined with Reciprocal Rank Fusion. | `BM25`, `VectorRanker`, `rrf`, `SearchIndex` |
| `flame/assistant.py` | Builds the prompt from retrieved records, calls Gemini, checks citations; extractive fallback. | `answer`, `offline_answer`, `check_citations` |
| `flame/ranking.py` | Relevance scoring and atmosphere coverage analysis. | `rank`, `atmosphere_fit`, `coverage_gaps` |
| `flame/evaluate.py` | Retrieval benchmark: Hit@1, Hit@3 and MRR for each search method. | `run`, `retrieval_metrics` |
| `data/habitats.json` | Reference crew atmospheres: oxygen fraction, pressure, gravity. | — |
| `tests/test_core.py` | Unit tests. Importer test files are generated at runtime. | — |
| `tests/benchmark.json` | 25 labelled questions (used by `flame/evaluate.py`) and 40 header variants (used by the tests). | — |

## Record schema

Each entry in `data/investigations.json` has the following fields:

```jsonc
{
  "id": "BASS-II", "name": "...", "family": "BASS", "hardware": "MSG (SPICE flow duct)", "year": 2014,
  "fuel_phase": "solid",              // solid | liquid | gas | smoke | dust | unknown
  "fuels": ["PMMA", ...], "sample_geometry": "...", "objective": "...",
  "conditions": {"o2_pct": [min, max], "pressure_psi": [min, max], "flow_cm_s": [min, max], "diluents": [...]},
  "variables": [...], "constants": [...], "measurements": [...], "key_findings": [...],
  "safety_pillars": {"prevention": 0-3, "detection": 0-3, "suppression": 0-3},
  "earth_applications": [...],
  "verified": false                   // true once derived from PSI test data
}
```

`validate()` checks that required fields are present, that identifiers are unique, and that no range is reversed.

## Relevance ranking

For habitat *h* and user priorities *p* (each 0–3):

| Term | Definition |
|---|---|
| pillar | `Σ p_k · pillar_k / (3 · Σ p_k)`: agreement between the investigation's focus and the user's priorities |
| atmosphere | `exp(-sqrt((ΔO2/10)² + (ΔP/4)²))`, where ΔO2 and ΔP are distances from the habitat to the tested range (zero inside it) |
| fuel | Fixed relevance by fuel type: solid 1.0, smoke 0.9, liquid 0.6, gas 0.5, dust 0.4, unknown 0.5 |

```
score = (0.45 · pillar + 0.35 · atmosphere + 0.2 · fuel) / Σ weights
```

The weights are defaults and can be adjusted in the sidebar. Dividing by their sum keeps the score in [0, 1] whatever the
slider values.

Worked example: BASS tested 15–21% O2 at 14.7 psi. For the Moon Base (30% O2, 10.2 psi), ΔO2 = 9 and ΔP = 4.5, so
atmosphere = `exp(-sqrt(0.9² + 1.125²))` ≈ 0.24.

`coverage_gaps()` reports, for each habitat and fuel type, the highest atmosphere fit among matching investigations. A value of 1.0
means at least one investigation tested that exact atmosphere.

## Retrieval

1. **BM25** scores records by query terms. Rare terms receive higher weight (inverse document frequency), repeated terms
   contribute with diminishing returns (k1 = 1.5), and longer records are normalised (b = 0.75).
2. **LSA** represents records as TF-IDF vectors, reduces them to 16 latent dimensions with truncated SVD, and ranks by cosine
   similarity, so records using related terminology can match without shared words.
3. **Reciprocal Rank Fusion** combines the two rankings. Each record receives `1 / (60 + rank)` from each method, and the
   contributions are summed. Ranks are used instead of raw scores because BM25 and cosine scores are on different scales.

`VectorRanker` without SVD provides the plain TF-IDF baseline used in the evaluation.

## Answer generation

1. The top five investigation records are serialised as JSON context.
2. Gemini receives a system instruction to answer only from that context and to cite identifiers in square brackets (temperature 0.2).
3. `check_citations()` extracts every bracketed citation and flags any that does not match a retrieved identifier.
4. If no key is configured, or the request fails, `offline_answer()` returns the retrieved records with objectives and key findings.

## Ingestion

NASA PSI publishes each investigation's "Experimental table" as a CSV. These are messy in practice, and the importer handles the
problems found in the real files:

- **Column names:** `match_columns()` assigns each standard field (investigation, fuel, oxygen, pressure, flow, objective) to the
  first column whose normalised header contains one of its keywords. Keywords are ordered strongest first, so in PSI-98 the
  `Material` column wins the fuel slot over `Sample Number`.
- **Units:** `unit_factor()` reads the unit from the header and converts to psi and cm/s (kPa, MPa, bar, atm, mmHg/torr; mm/s,
  m/s). Oxygen values of at most 1 are treated as mole fractions and multiplied by 100.
- **Messy cells:** `_cell_number()` turns text such as `21.5 - 21.7` into the mean (21.6) and `~ 21.5` into 21.5. Zero oxygen or
  pressure means "not recorded" and is ignored.
- **Encodings and delimiters:** `read_csv()` sniffs the delimiter and tries UTF-8, then cp1252 (needed for PSI-69, which contains a
  Windows en-dash), then latin-1.
- **Merging:** `merge_tests()` groups rows by investigation, matches them to existing records by identifier or name (ignoring case,
  punctuation and roman/arabic numerals, so `SAFFIRE-1` in a file name matches `Saffire-I`), and replaces condition ranges with
  the observed minimum and maximum. Unmatched names create new records.
- **Failures:** each file is processed independently. Non-CSV files, and CSVs with no oxygen, pressure or flow values (such as the
  BASS and ACME test logs), are listed as skipped under the Rank view's table.

Run `python -m flame.importer` to see what the current `data/resources/` folder produces without starting the app.

## Common modifications

| Task | Location |
|---|---|
| Add an investigation | Copy an existing record in `data/investigations.json` |
| Import official data | Place CSV files in `data/resources/` (see `docs/GUIDE.md`, section 3) |
| Recognise a new header or unit | `ALIASES` or `UNITS` in `flame/importer.py` |
| Change scoring | `DEFAULT_WEIGHTS` or `FUEL_RELEVANCE` in `flame/ranking.py` |
| Use a different language model | The `try` block in `answer()` in `flame/assistant.py` |
| Add a view | Add a label to `st.tabs([...])` in `app.py` and a corresponding `with` block |

After any change, run `python -m pytest`. After changes to retrieval or data, also run `python -m flame.evaluate` and update the
results table in `README.md`.
