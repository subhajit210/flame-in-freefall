# Flame in Freefall: Complete Project Context

## Read this first (instructions for the AI reading this file)

- **This file is the whole project.** Part 1 explains it in plain language. Part 2 contains the complete source code, tests,
  curated datasets and configuration. Answer questions about the project only from this file. If something is not in it, say
  so plainly instead of guessing.
- **Part 2 wins.** If the explanation in Part 1 ever disagrees with the code in Part 2, the code is correct.
- **Be honest about the data.** The 20 investigation records in `data/investigations.json` were hand-compiled by the owner from
  public NASA descriptions. Their condition ranges are approximate and marked `"verified": false`. Two records, FLEX and
  Saffire-I, are overwritten at load time with **real measured values** from NASA PSI CSV files included in the repository, so
  they become `"verified": true`. The 0–3 "safety pillar" scores are the owner's judgement, not NASA data. The 25-question
  benchmark was written and labelled by the owner.
- **Who is asking.** The owner built this for the NASA Space Apps Challenge 2026 and is preparing for AI/ML engineering
  interviews. Explain simply, define every technical term the first time it appears, and use small concrete examples.
  Never overstate what the project does.

## At a glance

| Item | Summary |
|---|---|
| What it does | A Streamlit web dashboard that (1) ranks NASA microgravity fire experiments by relevance to a chosen crew habitat, (2) shows which oxygen/pressure conditions have been tested and which have not, and (3) answers natural-language questions about the experiments with cited sources. |
| Problem / context | NASA Space Apps Challenge 2026, challenge "Flame in Freefall". NASA's ISS combustion experiments (BASS, Saffire, FLEX, ACME, SAME…) are published in the PSI data system but are hard to find and compare. Planned Moon habitats use ~30% oxygen at 10.2 psi, where materials burn more easily, and it is unclear which past experiments apply. |
| Tech stack | Python 3.11–3.13, Streamlit (UI), pandas (tables), Plotly (chart), scikit-learn (TF-IDF, SVD, cosine), google-genai (Gemini API), pytest (tests), GitHub Actions (CI), Streamlit Community Cloud (hosting). |
| Size | 740 lines of Python in 7 modules (`app.py` + 6 files in `flame/`), plus 172 lines of tests. 18 unit tests. |
| Data | 20 curated investigation records (JSON), 6 reference crew atmospheres (JSON), 4 real NASA PSI CSV tables (2 used: 276 test rows; 2 skipped because they contain no numeric conditions). 25 labelled benchmark questions and 40 header variants. |
| Headline results | Hybrid search (BM25 + LSA fused with RRF): **MRR 0.980, Hit@1 96%, Hit@3 100%** vs TF-IDF baseline **MRR 0.893, Hit@1 80%**, on 25 questions. Ingestion: 276 real test rows, 2 of 20 records verified. Coverage finding: best solid-material fit for the Moon base atmosphere is 0.25 (Saffire-I). |
| Speed / scale | About 1.4 ms per hybrid query on a laptop (20 records). Everything is in memory; the dataset is small by design. |

## Main components

| Component | What it does | Technique | Key settings |
|---|---|---|---|
| CSV importer | Turns messy NASA PSI tables into clean test rows and updates records | Keyword column matching, unit conversion, text-range parsing, encoding fallback, name folding | 6 pressure units, 3 flow units, encodings utf-8-sig → cp1252 → latin-1 |
| BM25 ranker | Keyword search | Okapi BM25, hand-written | k1 = 1.5, b = 0.75, English stop words removed |
| LSA ranker | Meaning-based search | TF-IDF + TruncatedSVD + cosine similarity | 16 dimensions, `random_state=0`, unigrams |
| TF-IDF baseline | Comparison point for evaluation | TF-IDF + cosine similarity | unigrams + bigrams, sublinear tf |
| Rank fusion | Combines BM25 and LSA | Reciprocal Rank Fusion, hand-written | k = 60 |
| Assistant | Answers questions from retrieved records | RAG with Gemini + regex citation check + offline fallback | `gemini-2.5-flash`, temperature 0.2, top 5 records |
| Ranking model | Scores experiments for a habitat | Weighted average of 3 terms in [0, 1] | weights 0.45 / 0.35 / 0.2, O2 scale 10 pts, pressure scale 4 psi |
| Coverage analysis | Finds untested atmospheres | Best atmosphere fit per habitat × fuel type | 1.0 = tested exactly |
| Evaluator | Measures search quality | Hit@1, Hit@3, MRR | 25 questions |

## File map

| File | Job |
|---|---|
| `app.py` | Streamlit user interface: sidebar controls and three tabs (Rank, Atmosphere gaps, Ask). No analysis logic. |
| `flame/__init__.py` | Empty file that makes `flame` a Python package. |
| `flame/data.py` | Loads and validates the JSON datasets, flattens records into a table, builds each record's searchable text. |
| `flame/importer.py` | Reads NASA PSI CSVs, maps columns, converts units, merges measured ranges into records. |
| `flame/ranking.py` | Relevance score for a habitat and the coverage-gap table. |
| `flame/search.py` | BM25, TF-IDF/LSA rankers, Reciprocal Rank Fusion, and the `SearchIndex` that combines them. |
| `flame/assistant.py` | Builds the Gemini prompt from retrieved records, checks citations, offline fallback answer. |
| `flame/evaluate.py` | Retrieval benchmark: Hit@1, Hit@3, MRR for each search method. |
| `data/investigations.json` | 20 curated ISS combustion investigation records. |
| `data/habitats.json` | 6 reference crew atmospheres (oxygen %, pressure, gravity, notes). |
| `data/resources/*.csv` | 4 real NASA PSI "Experimental table" CSVs (FLEX, Saffire-I, BASS, ACME s-Flame). |
| `data/resources/.gitkeep` | Empty file that keeps the folder in git. |
| `tests/test_core.py` | 18 unit tests. |
| `tests/benchmark.json` | 25 labelled retrieval questions and 40 header-to-column cases. |
| `requirements.txt` | Python dependencies. |
| `.github/workflows/tests.yml` | CI: installs dependencies, runs pytest and the benchmark on every push and pull request. |
| `.gitignore` | Keeps the virtual environment, caches, secrets and private notes out of git. |
| `README.md` | Project overview, method, results, install. |
| `docs/GUIDE.md` | User guide: setup, demo walkthrough, adding NASA data, deployment, troubleshooting. |
| `docs/HOW_IT_WORKS.md` | Code walkthrough: modules, schema, formulas. |
| `docs/PROJECT_CONTEXT.md` | This file. |
| `LICENSE` | MIT license for the code, docs and curated seed data (NASA data keeps its own terms). |

---

# PART 1: FULL EXPLANATION

## 1. In simple English

**What it is.** A small web app about fire safety in spacecraft. NASA has run about two decades of fire experiments on the
International Space Station (ISS). This app collects 20 of them in one place and helps a user answer three questions for a
chosen crew environment (for example "Moon base"):

1. Which experiments matter most for my fire-safety needs?
2. Which oxygen/pressure conditions have actually been tested, and where are the gaps?
3. What do the experiments say about a topic, with sources?

**Everyday analogy.** Think of a librarian for a small shelf of 20 lab reports.
- *Rank tab*: you say "I'm building a Moon base and I care most about preventing fires"; the librarian scores every report
  on a checklist and hands you the best ones first.
- *Atmosphere gaps tab*: the librarian draws a map of the conditions each report covered and points at the empty areas.
- *Ask tab*: you ask a question in your own words; the librarian finds the 5 most relevant reports (search), then a writing
  assistant (Gemini) summarises only those reports and must cite them. The librarian then checks every citation is one of the
  5 reports it actually handed over.

**Where the data comes from.**
- 20 investigation records written by hand from public NASA descriptions (approximate; marked unverified).
- 4 real CSV files downloaded from NASA's Physical Science Informatics (PSI) system. Two (FLEX, Saffire-I) contain measured
  oxygen/pressure/flow per test and update those records with real values; two (BASS, ACME s-Flame) are logs without numeric
  conditions and are skipped with a reason.
- 6 crew atmospheres (Earth, ISS, Moon base, exploration atmosphere, Mars (assumed), spacesuit) from public descriptions.

**How well it works.** On 25 questions written by the owner, the hybrid search puts a correct experiment first 96% of the
time and in the top 3 100% of the time (MRR 0.980), against 80% / 100% (MRR 0.893) for a simple TF-IDF baseline.

**What it is NOT.**
- Not a fire model or physics simulation. It does not predict whether something will burn.
- Not trained machine learning. Nothing is trained on labels; LSA is an unsupervised matrix factorisation, and Gemini is used
  through an API.
- Not a large-scale system. 20 records, all in memory.
- Not authoritative data. Most condition ranges are approximate; only 2 records use measured values.
- The citation check *flags* possibly made-up citations; it cannot *prevent* the model from writing them, and it cannot check
  whether a correctly cited record actually supports the sentence.

## 2. Problem context and requirements

There is no official problem statement file in the repository. The context below comes from `README.md` and the notes in
`data/habitats.json`.

- **Challenge:** NASA Space Apps Challenge 2026, "Flame in Freefall".
- **Background:** results of ISS combustion experiments are published through NASA PSI (https://psi.ssl.nasa.gov), but each
  investigation used different fuels, hardware, atmospheres and measurements, so they are hard to find and compare.
- **Why now:** to shorten spacesuit "pre-breathe" (breathing pure oxygen before a spacewalk to avoid decompression sickness),
  Moon base and pressurised rover atmospheres are expected to be **≥30% oxygen at ≤10.2 psi** (the habitats file cites the
  challenge brief for this), versus 20.9% at 14.7 psi on Earth. Materials burn more easily at higher oxygen fractions.
- **What the project delivers against that:** a ranking of relevant experiments, a map of tested vs untested atmospheres
  (the coverage gap), and a cited Q&A over the experiments.

## 3. Tech stack and why

| Piece | Used for | Why this choice |
|---|---|---|
| Python | Everything | Standard for data/ML work; all libraries below are Python. |
| Streamlit (`==1.66.1`, pinned) | Web UI | Turns a Python script into a web app with widgets; free hosting on Streamlit Community Cloud. Pinned so the hosted app and local runs match. |
| pandas | Tables, CSV reading | De-facto standard for tabular data; `read_csv(sep=None)` sniffs delimiters. |
| Plotly | Atmosphere chart | Interactive (hover, zoom) and renders natively in Streamlit. |
| scikit-learn | `TfidfVectorizer`, `TruncatedSVD`, `cosine_similarity` | Reliable, well-known implementations; avoids writing linear algebra by hand. |
| google-genai | Gemini API calls | Gemini has a free tier (key from Google AI Studio), which suits a hackathon. |
| pytest | Unit tests | Standard Python test runner; `tmp_path` fixture makes temporary files for importer tests. |
| GitHub Actions | CI | Runs tests and the benchmark on every push / pull request. |

Deliberately **not** used: vector databases, neural embedding models, LangChain or other frameworks. With 20 records they
would add dependencies and complexity without a measurable benefit, and the hand-written parts are easier to explain.

**Terms used above.** *API* = a way for a program to call a service over the internet. *CI* (continuous integration) = a
server that automatically runs tests whenever code is pushed.

## 4. Architecture (data flow)

```
                  data/investigations.json (20 curated records)
                                 │
data/resources/*.csv ──> importer.load_resources()  ──> per-test rows (276)
   (NASA PSI tables)       match columns, convert           │
                           units, parse cells               ▼
                                              importer.merge_tests()
                                              replace ranges with measured min/max,
                                              mark verified
                                 │
                                 ▼
                       data.load_dataset() ──> validate() ──> records (20, 2 verified)
                                 │
         ┌───────────────────────┼─────────────────────────────┐
         ▼                       ▼                             ▼
 ranking.rank()           ranking.coverage_gaps()      search.SearchIndex(records)
 (habitat + priorities    (habitat × fuel type          BM25 ─┐
  + weights → score)       → best atmosphere fit)       LSA ──┴─> RRF ─> top 5 records
         │                       │                             │
         ▼                       ▼                             ▼
     Rank tab            Atmosphere gaps tab         assistant.answer(question, hits)
                                                      Gemini (if key) + check_citations()
                                                      else offline_answer()
                                                               │
                                                               ▼
                                                            Ask tab

 flame/evaluate.py: SearchIndex over the seed records + tests/benchmark.json → Hit@1, Hit@3, MRR
```

`app.py` loads everything once per session with `@st.cache_resource` (Streamlit keeps the result in memory instead of
recomputing it on every click).

## 5. Data

### 5.1 Investigation records (`data/investigations.json`)

20 records: BASS, BASS-II, Saffire-I, Saffire-II, Saffire-III, SAME, SAME-R, DAFT, DAFT-2, FLEX, FLEX-2, CFI, SPICE, SLICE,
ACME-CLD, ACME-sFlame, ACME-FlameDesign, ACME-BRE, ACME-EFIELD, ACME-CFIG.

By fuel type ("fuel_phase"): gas 8, solid 5, liquid 3, smoke 2, dust 2.

Each record has these fields (see the full file in Part 2):

| Field | Meaning |
|---|---|
| `id`, `name`, `family`, `hardware`, `year` | Identity. `family` groups related flights (e.g. SAME and SAME-R). |
| `fuel_phase` | solid, liquid, gas, smoke, dust or unknown. |
| `fuels`, `sample_geometry`, `objective` | What burned, its shape, what the experiment set out to learn. |
| `conditions` | `o2_pct` [min, max] in %, `pressure_psi` [min, max], `flow_cm_s` [min, max], `diluents` (gases mixed in). |
| `variables`, `constants`, `measurements`, `key_findings`, `earth_applications` | Lists of text. |
| `safety_pillars` | 0–3 scores for prevention, detection, suppression (owner's judgement). |
| `verified` | `false` in the file; set to `true` by the importer when PSI data replaces the conditions. |
| `n_tests` | Added by the importer: number of PSI test rows used. |

`validate()` in `flame/data.py` stops the app with a clear message if a required field is missing, an id is duplicated, or a
range has min > max.

### 5.2 Crew atmospheres (`data/habitats.json`)

| id | Name | O2 % | Pressure psi | Gravity g |
|---|---|---|---|---|
| earth | Earth (sea level) | 20.9 | 14.7 | 1.0 |
| iss | ISS / Orion cabin | 21.0 | 14.7 | 0.0 |
| lunar_base | Moon Base / pressurized rover | 30.0 | 10.2 | 0.16 |
| exploration | Exploration atmosphere (8.2 psi / 34%) | 34.0 | 8.2 | 0.16 |
| mars | Mars habitat (assumed) | 34.0 | 8.2 | 0.38 |
| spacesuit | Spacesuit | 100.0 | 4.3 | 0.16 |

Gravity and `ventilation_cm_s` are stored and gravity is shown in the sidebar caption, but **neither is used in scoring**.

### 5.3 NASA PSI CSV files (`data/resources/`)

| File | Rows | Result |
|---|---|---|
| `PSI-69_Experimental table_FLEX.csv` | 274 tests | Used. Pressure in mmHg, oxygen as mole fraction, cp1252 encoding. Updates **FLEX**: O2 12–34%, pressure 10.18–44.86 psi. |
| `PSI-98_Experimental table_SAFFIRE-1.csv` | 4 rows (2 tests + 2 non-test rows) | Used. Oxygen as text such as `21.5 - 21.7`. Updates **Saffire-I**: O2 21.5–21.6%; pressure kept at 14.7 (no pressure column). |
| `PSI-26_Experimental table_BASS.csv` | 122 | Skipped: a test log (date, test number, sample) with no oxygen, pressure or flow columns. |
| `PSI-23_Experimental table_ACME s-Flame.csv` | 18 | Skipped: atmosphere is free text like "~21% O2 with N2"; no recognised numeric column. |

Total: **276 test rows** (274 FLEX + 2 Saffire-I). These files are summarised, not included, in Part 2 (headers and first rows
are shown there).

### 5.4 Storage

No database. Everything is read from JSON/CSV files at startup and kept in memory. The Gemini key is read from
`.streamlit/secrets.toml` (locally) or Streamlit Cloud secrets (hosted), never from the repository.

## 6. Interfaces

There is no web API. The interfaces are one UI and three commands.

### 6.1 Streamlit UI (`streamlit run app.py`, http://localhost:8501)

**Sidebar**
- *Target habitat* dropdown (default: Moon Base / pressurized rover), with a caption of its O2, pressure, gravity and notes.
- *Fire safety priority* sliders 0–3: Prevention (default 3), Detection (default 1), Suppression (default 2).
- *Ranking weights* expander: sliders 0–1 for pillar (0.45), atmosphere (0.35), fuel (0.2), step 0.05.
- Status lines: "AI assistant: Gemini (online)" or "offline mode"; "NASA PSI data: 276 test rows · 2 files skipped".
- *Reload data/resources* button: clears the cache and reloads files.

**Header metrics:** Investigations (20), Verified from PSI data (2), Max O2 tested (85%, ACME-CFIG), Crew atmospheres (6).

**Tab 1 – Rank:** ranked table (id, name, fuel_phase, score as a progress bar, pillar, atmosphere, fuel, and a "why" sentence),
an expander with the top pick's objective and findings, then the full data table with a fuel-type filter, a "Download CSV"
button, and a caption for each skipped file.

**Tab 2 – Atmosphere gaps:** Plotly chart with one shaded box per investigation (x = oxygen %, y = pressure psi, colour = fuel
type, boxes padded by 0.5 pts / 0.2 psi so single-condition tests are visible) and a black star per crew atmosphere. Below it,
a coverage table (habitat × fuel type → best atmosphere fit) and a warning if no solid-material test covers the selected habitat.

**Tab 3 – Ask:** a text box; the question is searched with hybrid search (top 5), the answer is shown, and a caption lists the
retrieved ids.

### 6.2 Commands

| Command | What it does |
|---|---|
| `streamlit run app.py` | Starts the app. |
| `python -m pytest` | Runs the 18 unit tests. |
| `python -m flame.evaluate` | Prints the retrieval benchmark table. |
| `python -m flame.importer` | Previews what `data/resources/` would load (rows, mapping, skipped files) without the UI. |

## 7. Every component in detail

### 7.1 Data loading and validation (`flame/data.py`)

- **Problem:** the rest of the code needs clean, consistent records.
- **How:** `load_investigations()` reads the JSON and calls `validate()`. `load_dataset()` additionally runs the importer on
  `data/resources/`, merges measured ranges, and validates again. `to_dataframe()` flattens each record to one table row
  (o2_min, o2_max, p_min_psi, …, verified, n_tests). `record_text()` joins every text field plus sentences like
  `"oxygen 15-21 percent"` into one string; this string is what search indexes.
- **Why:** failing fast on bad data is better than a confusing chart later. Putting numbers into the searchable text lets a
  query like "high oxygen" match records whose conditions mention oxygen.

### 7.2 CSV importer (`flame/importer.py`)

**Problem:** NASA PSI tables are inconsistent: different column names, units, delimiters, encodings, and text instead of numbers.

**Step by step:**
1. `load_resources(folder)` loops over every non-hidden file. Non-CSV files are skipped with reason
   `"not a CSV file (.ext)"`. Any exception while reading one file is caught and recorded as a skip, so one bad file never
   crashes the app.
2. `read_csv(path)`: `pandas.read_csv(sep=None, engine="python")` sniffs the delimiter (`,` `;` or tab). Encodings are tried in
   order **utf-8-sig** (UTF-8 that also strips a byte-order mark), **cp1252** (Windows encoding; needed for PSI-69's en-dash),
   then **latin-1** (accepts any byte, so it never fails).
3. `match_columns(columns)`: each header is lowercased, punctuation becomes spaces, and it is split into words. For each
   standard field, keywords are tried strongest first and the first unused column containing that word wins:
   - investigation: investigation, experiment, payload, project, study
   - fuel: fuel, material, sample
   - o2_pct: o2, oxygen, xo2, o (the bare "o" is a last resort for FLEX's "O initial ambient composition; mole fraction")
   - pressure_psi: pressure, press
   - flow_cm_s: flow, velocity, speed
   - objective: objective, description, summary
   Example: PSI-98 has "Sample Number" and "Material"; "material" is tried before "sample", so Material becomes the fuel column.
4. `unit_factor(std, header)` reads the unit from the header and returns a multiplier:
   - pressure → psi: kPa × 1/6.895, MPa × 145.04, bar × 14.504, atm × 14.696, mmHg × 0.0193368, torr × 0.0193368
   - flow → cm/s: mm/s × 0.1, cm/s × 1, m/s × 100 ("cm/s" is checked before "m/s" so it isn't mistaken)
   - no unit found → 1.0 (assumed already psi or cm/s)
5. `_cell_number(value)` finds all numbers in a cell with a regex and returns their mean: `"21.5 - 21.7"` → 21.6,
   `"~ 21.5"` → 21.5, `"<10"` → 10. No number → NaN (missing).
6. `normalize_table()` builds the standard columns. O2 or pressure ≤ 0 becomes missing (0 means "not recorded"; flow of 0 is
   allowed). If the largest oxygen value is ≤ 1.0 the column is a mole fraction and is multiplied by 100. Rows with no oxygen,
   pressure **and** no flow are dropped. If there is no investigation column, the file name is used.
7. A table that ends up empty is skipped with reason `"no oxygen, pressure or flow values"`.
8. `merge_tests(records, tests)` groups rows by investigation and finds the matching record with `_fold()`: lowercase, drop
   punctuation, turn Roman numerals i–viii into digits. So `SAFFIRE-1` and `Saffire-I` both become `saffire1`. If there is no
   exact match, the longest known id/name (at least 4 characters) contained in the folded string wins; this is how
   `PSI-98_Experimental table_SAFFIRE-1` maps to Saffire-I. Each condition range is replaced by the measured
   [min, max] (rounded to 2 decimals), and the record gets `verified: true` and `n_tests`. Unknown investigations become new
   minimal records (fuel_phase "unknown", pillars 1/1/1).

**Why this approach:** a keyword-and-rules mapper is transparent, needs no training data, and each rule exists because a real
PSI file needed it. The 40 header cases in `tests/benchmark.json` check it. Alternative (asking an LLM to map columns) would
be less predictable and harder to test.

### 7.3 Ranking model (`flame/ranking.py`)

**Problem:** given a habitat and the user's priorities, which experiments are most relevant?

```
score = (w_pillar·pillar + w_atm·atmosphere + w_fuel·fuel) / (w_pillar + w_atm + w_fuel)
defaults: w_pillar = 0.45, w_atm = 0.35, w_fuel = 0.2
```

- **pillar** = Σ (priority_k × pillar_k) / (3 × Σ priority_k), over prevention, detection, suppression. Example: priorities
  3/1/2 and a record with pillars 3/0/2 → (9+0+4)/(3×6) = 0.72. If all priorities are 0 the divisor uses 1.
- **atmosphere** = exp(−sqrt((ΔO2/10)² + (ΔP/4)²)). ΔO2 is how many oxygen percentage points the habitat lies outside the
  tested range (0 if inside), ΔP the same in psi. Dividing by 10 and 4 puts them on one scale (10 points of O2 count like
  4 psi). Inside the range → 1.0; the score decays smoothly outside.
  *Worked example:* BASS tested 15–21% O2 at 14.7 psi. Moon base = 30% / 10.2 psi → ΔO2 = 9, ΔP = 4.5 →
  exp(−sqrt(0.81 + 1.27)) = exp(−1.44) ≈ **0.24**.
- **fuel** = fixed relevance: solid 1.0, smoke 0.9, liquid 0.6, gas 0.5, dust 0.4, unknown 0.5 (solids such as fabric, foam
  and wiring are the main fire load in a cabin).
- Dividing by the sum of weights keeps the score in [0, 1] whatever the sliders say.
- `explain()` writes the "why" column, e.g. "O2 tested 15-21% vs target 30% (extrapolation); pressure tested 14.7-14.7 psi vs 10.2 psi".

**Real output** (Moon base, default priorities 3/1/2, default weights):

| Rank | id | score | pillar | atmosphere | fuel |
|---|---|---|---|---|---|
| 1 | ACME-BRE | 0.725 | 0.61 | 1.00 | 0.5 |
| 2 | FLEX | 0.695 | 0.50 | 1.00 | 0.6 |
| 3 | FLEX-2 | 0.645 | 0.39 | 1.00 | 0.6 |
| 4 | BASS | 0.633 | 0.78 | 0.24 | 1.0 |
| 5 | BASS-II | 0.633 | 0.78 | 0.24 | 1.0 |

For the ISS cabin, every atmosphere score is 1.0 except Saffire-I at 0.95 (its measured 21.5–21.6% is just above 21%).

**Why deterministic and not an LLM:** the same inputs always give the same ranking, every number can be explained, and it
works offline. **Complexity:** O(records), trivial at 20.

### 7.4 Coverage-gap analysis (`ranking.coverage_gaps`)

For every habitat and fuel type, it takes the best atmosphere fit among records of that fuel type. Real output:

| Habitat | dust | gas | liquid | smoke | solid |
|---|---|---|---|---|---|
| Earth (sea level) | 0.99 | 1.00 | 1.00 | 0.99 | 1.00 |
| ISS / Orion cabin | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Moon Base / pressurized rover | 0.24 | 1.00 | 1.00 | 0.24 | **0.25** |
| Exploration atmosphere | 0.12 | 1.00 | 1.00 | 0.12 | 0.13 |
| Mars habitat (assumed) | 0.12 | 1.00 | 1.00 | 0.12 | 0.13 |
| Spacesuit | 0.00 | 0.05 | 0.00 | 0.00 | 0.00 |

**Finding:** every solid-material test in the dataset was at ≤ ~21.6% oxygen and 14.7 psi, so none covers the Moon base
atmosphere (best: Saffire-I, 0.25), even though solids are the main cabin fire load. Tests above 30% oxygen used gas or liquid
fuels only. This is a finding about the curated dataset, not about all NASA data.

### 7.5 Search (`flame/search.py`)

**Problem:** find the right records for a free-text question, both when the user uses the record's exact words and when they
paraphrase.

**Tokenising:** lowercase, split into letters/digits, drop scikit-learn's English stop words ("the", "of", …).

**BM25 (class `BM25`, hand-written)** – a classic search-engine scoring formula.
- IDF (inverse document frequency) of word w: `log(1 + (N − df + 0.5) / (df + 0.5))`, where N = number of records and
  df = records containing w. Rare words get a high weight, common ones low. This "+1" form never goes negative.
- Per record and query word: `idf × tf × (k1 + 1) / (tf + k1 × (1 − b + b × len / avg_len))`.
  tf = times the word appears in the record. **k1 = 1.5** controls saturation (the 5th repeat adds much less than the 1st);
  **b = 0.75** controls length normalisation (long records don't win just by having more words).
- Score = sum over the query's distinct words. Complexity: O(query words × records).

**TF-IDF baseline and LSA (class `VectorRanker`)**
- *TF-IDF:* each record becomes a vector with one number per word: (how often it appears, `sublinear_tf=True` = 1 + log(count))
  × (how rare it is across records). The baseline uses single words **and word pairs** (`ngram_range=(1, 2)`). Ranking is by
  *cosine similarity*, the cosine of the angle between query vector and record vector (1 = same direction, 0 = nothing shared).
- *LSA (Latent Semantic Analysis):* the TF-IDF matrix (unigrams only) is compressed by **TruncatedSVD** to
  `min(16, N − 1)` = **16** dimensions (`random_state=0`, so results repeat). SVD (singular value decomposition) finds the
  directions along which words co-occur; words that appear in similar records ("extinguish", "suppression") end up close, so a
  query can match a record without sharing exact words. The query is projected the same way and compared by cosine similarity.
  LSA is only built if there are at least 3 records.

**Reciprocal Rank Fusion (function `rrf`, hand-written)**
- For each ranker, sort records by score; a record at position r gets `1 / (60 + r)`. Add the contributions from BM25 and LSA.
  A ranker that scored the record 0 gives it nothing. Maximum possible fused score = 2/61 ≈ 0.033.
- Example (from the tests): scores A = [3, 2, 1], B = [1, 3, 2]. Item 0 is 1st + 3rd → 1/61 + 1/63; item 1 is 2nd + 1st →
  1/62 + 1/61, which is larger, so item 1 wins: being high in both beats being top in one.
- **Why ranks, not scores:** BM25 scores are unbounded (e.g. 0–15), cosine is 0–1; adding them would let BM25 dominate.
  Ranks need no calibration. **k = 60** is the constant from the original paper (Cormack et al., 2009); it softens the gap
  between rank 1 and rank 2.

**`SearchIndex`** builds bm25, tfidf and (if ≥3 records) lsa once. `search(query, k=5, method="hybrid")` returns the top-k
(record, score) pairs with score > 0; an empty query returns [].

**Why this design over alternatives:** neural embeddings (e.g. sentence transformers) would add a large model download for 20
records; the benchmark shows BM25+LSA already reaches 96% Hit@1. A vector database is unnecessary at this size.

### 7.6 Assistant (`flame/assistant.py`)

**RAG (retrieval-augmented generation)** = retrieve relevant documents first, then let the language model answer using only
those, so the answer is grounded in real data instead of the model's memory.

1. `app.py` calls `index.search(question, k=5)`.
2. If `GEMINI_API_KEY` is not set, or nothing was retrieved → `offline_answer()`.
3. Otherwise each hit is cut down by `_compact()` to id, name, hardware, fuel_phase, fuels, objective, conditions, variables,
   measurements, key_findings, verified, and sent as JSON context.
4. Model `gemini-2.5-flash` (overridable with `GEMINI_MODEL`), **temperature 0.2** (low randomness). System prompt: answer only
   from the records, cite ids in square brackets like `[BASS-II]`, under 200 words, bullet points, say when the records don't
   cover something, and note that `verified=false` values are approximate.
5. **Citation check** `check_citations(text, hits)`: regex `\[([^\[\]]+)\]` finds every bracketed citation; comma-separated
   ids are split (`[BASS, BASS-II]`), lowercased and compared to the retrieved ids. Any not in that set is appended as a
   warning: "Citation check: … not in retrieved sources - verify." Example: `"ok [BASS] bad [Apollo-1]"` with only BASS
   retrieved → `["apollo-1"]`.
6. An empty response falls back to the offline answer; any exception (network, quota, bad key) returns the offline answer plus
   "AI call failed (ErrorType)".

`offline_answer()` lists each retrieved record with its objective, O2 and pressure range, and first key finding, then notes
"Offline mode". The hosted app currently runs in this mode unless a key is added to Streamlit Cloud secrets.

**Why:** grounding plus a checkable citation format makes hallucinated sources visible; the fallback keeps the app usable with
no key, no network or no quota.

### 7.7 Evaluator (`flame/evaluate.py`)

Loads the 25 questions from `tests/benchmark.json`, builds a `SearchIndex` over the **seed** records (`load_investigations()`,
without the PSI merge, so results do not change when data files are added), and for each method searches each question with
k = 50, finds the position of the first correct id, and computes Hit@1, Hit@3, MRR and ms/query. See section 9.

### 7.8 User interface (`app.py`)

Copies `GEMINI_API_KEY` / `GEMINI_MODEL` from Streamlit secrets into environment variables (if present), loads everything once
with `@st.cache_resource`, then draws the sidebar and three tabs described in section 6.1. It contains no analysis logic; it
only calls the functions above.

## 8. Tunable settings

| Setting | Where | Default |
|---|---|---|
| Ranking weights | `DEFAULT_WEIGHTS` in `ranking.py`; sidebar sliders | pillar 0.45, atmosphere 0.35, fuel 0.2 |
| Priorities | Sidebar sliders (0–3) | prevention 3, detection 1, suppression 2 |
| Default habitat | `app.py` selectbox `index=2` | Moon Base / pressurized rover |
| Fuel relevance | `FUEL_RELEVANCE` in `ranking.py` | solid 1.0, smoke 0.9, liquid 0.6, gas 0.5, dust 0.4, unknown 0.5 |
| Atmosphere scales | `O2_SCALE_PCT`, `PRESSURE_SCALE_PSI` | 10.0 points, 4.0 psi |
| BM25 | `BM25(k1, b)` | k1 = 1.5, b = 0.75 |
| LSA dimensions | `VectorRanker(texts, dims=16)` in `SearchIndex` | 16 |
| RRF constant | `RRF_K` in `search.py` | 60 |
| Results per question | `index.search(question, k=5)` in `app.py` | 5 |
| Gemini model | `GEMINI_MODEL` env/secret | `gemini-2.5-flash` |
| Temperature | `answer()` in `assistant.py` | 0.2 |
| Column keywords / units | `ALIASES`, `UNITS` in `importer.py` | see 7.2 |

## 9. Results and evaluation

**Benchmark:** 25 natural-language questions in `tests/benchmark.json`, written to avoid investigation names (e.g. "Which
tests measured how big smoke particles are when cabin materials overheat?" → relevant: SAME, SAME-R). According to the
README, labels were fixed before any method was run.

**Metrics**
- **Hit@1**: share of questions where the first result is a correct investigation.
- **Hit@3**: share where a correct investigation is somewhere in the top 3.
- **MRR (Mean Reciprocal Rank)**: average of 1 / (position of the first correct result). First → 1, second → 0.5,
  third → 0.333. 1.0 means always first.
- **ms/query**: average search time, measured with `time.perf_counter()`.

**Command:** `python -m flame.evaluate`. **Baseline:** TF-IDF with cosine similarity. **Real output (run for this file):**

```
Retrieval: 25 labelled questions

Method                      Hit@1  Hit@3     MRR  ms/query
TF-IDF (baseline)             80%   100%   0.893      1.19
BM25                          92%   100%   0.960      0.12
LSA (TruncatedSVD)            96%    96%   0.970      1.40
Hybrid BM25 + LSA (RRF)       96%   100%   0.980      1.37
```

(ms/query varies by machine and run; the quality numbers are deterministic.)

**How the MRR numbers come out:** TF-IDF put the first correct answer 1st for 20 questions, 2nd for 4 and 3rd for 1:
(20×1 + 4×0.5 + 1×0.333)/25 = 22.33/25 = **0.893**. Hybrid: 1st for 24, 2nd for 1: (24 + 0.5)/25 = 24.5/25 = **0.980**.

**Reading it:** the hybrid is the only method best on all three metrics. LSA alone ties on Hit@1 but misses one question from
its top 3 (Hit@3 96%); BM25 catches that one, and fusion keeps both strengths. Each question is worth 4 percentage points of
Hit@k, so these differences are a few questions; the benchmark is small and self-labelled, so it shows relative behaviour, not
absolute accuracy.

**Other verified figures:** 276 PSI test rows loaded; 2 files skipped; 2 of 20 records verified; 40/40 header cases mapped
correctly (checked by a test); 18/18 tests pass.

## 10. Design decisions and trade-offs

| Decision | Why | Cost |
|---|---|---|
| BM25 and RRF written by hand | Small, explainable, shows understanding | Less optimised than a library (irrelevant at 20 records) |
| LSA instead of neural embeddings | No model download, deterministic, fast | Weaker at deep paraphrase than modern embeddings |
| Fuse by rank (RRF) not by score | Scores on different scales | Discards how *much* better the top item was |
| Deterministic ranking separate from the LLM | Reproducible, works offline, explainable | Weights and fuel relevance are hand-chosen, not learned |
| Citation check by regex | Cheap, catches invented ids | Cannot verify a cited record supports the claim |
| CSV-only ingestion | PSI publishes "Experimental tables" as CSV; fewer dependencies | Excel/PDF must be converted by hand |
| Measured min/max replaces ranges | Simple, uses real data | A [min, max] box can claim coverage for a combination never tested together (e.g. FLEX spans 12–34% and 10.18–44.86 psi, so it scores 1.0 for the Moon base even if no single test was at 30% and 10.2 psi) |
| Gravity removed from scoring | No partial-gravity combustion data in PSI to justify it | Moon/Mars gravity differences are ignored |
| Evaluate on seed records | Benchmark stays stable as data files change | Doesn't measure search on merged records |
| Pinned Streamlit version | Hosted and local behave the same | Manual upgrades |

## 11. Limitations and out of scope

- 18 of 20 records have approximate, hand-compiled condition ranges.
- Safety-pillar scores, fuel relevance and weights are editorial judgements.
- Benchmark: 25 questions, written and labelled by the owner, on 20 records. Small and possibly biased.
- Min/max envelopes over-state coverage (see section 10).
- No partial-gravity data; gravity is not modelled.
- Only CSV files are ingested; the BASS and ACME s-Flame PSI tables have no numeric conditions, so they don't update records.
- The citation check flags unknown ids only; it doesn't check factual support, and Gemini answers are not evaluated by a metric.
- No user accounts, database, API or persistence; not designed for large datasets.
- The hosted app runs offline (template answers) unless a Gemini key is added to Streamlit Cloud secrets.

## 12. Testing

One test file, `tests/test_core.py`, **18 tests**, all passing (`18 passed` with the project's virtual environment):

| Group | Tests | What they check |
|---|---|---|
| Data + ranking | 5 | Dataset loads (≥15 records, min ≤ max); atmosphere fit is 1.0 inside and decays outside; scores are in [0, 1] and sorted; detection priority puts SAME first for the ISS; the Moon base solid-material gap is detected (< 1). |
| Search + assistant | 6 | BM25 prefers rare matching words; RRF rewards items high in both rankings; "smoke particle detector" returns a SAME-family record first; offline answer cites `[FLEX…`; citation check flags `[Apollo-1]`; hybrid MRR ≥ TF-IDF MRR and hybrid Hit@3 ≥ 0.9. |
| Importer (synthetic) | 4 | All 40 header variants map correctly; messy headers map to the 5 fields; a semicolon CSV converts fraction→%, kPa→psi, mm/s→cm/s and skips `paper.pdf` and a log CSV; merge updates BASS-II (17–19%, verified, 2 tests) and adds a new record. |
| Importer (real PSI schema) | 3 | PSI-98 layout: Material beats Sample Number, `21.5 - 21.7` → 21.6, file name maps to Saffire-I, pressure kept; PSI-69 layout: cp1252 bytes, mmHg → psi (2320 mmHg ≈ 44.86 psi), mole fraction → %, 0 mmHg treated as missing. |

Test files are generated at runtime in pytest's temporary folder (`tmp_path`), so tests don't depend on the real
`data/resources/` contents. CI (`.github/workflows/tests.yml`) runs `pip install -r requirements.txt`, `python -m pytest -q`
and `python -m flame.evaluate` on Ubuntu with Python 3.12 for every push and pull request.

## 13. How to run

Requires Python 3.11–3.13. On Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

macOS/Linux: `source .venv/bin/activate` instead of the second line.

Run the app (opens http://localhost:8501):

```powershell
streamlit run app.py
```

Optional, for Gemini answers: create `.streamlit/secrets.toml` with `GEMINI_API_KEY = "..."` (free key from Google AI Studio).

Tests (expected last line: `18 passed`):

```powershell
python -m pytest -q
```

Benchmark (expected: the table in section 9):

```powershell
python -m flame.evaluate
```

Importer preview (expected: `Test rows: 276`, 2 investigations mapped to FLEX and Saffire-I, `Skipped: 2`):

```powershell
python -m flame.importer
```

Expected first screen: Moon Base selected, metrics 20 / 2 / 85% / 6, ranking led by ACME-BRE (0.725), FLEX (0.695), FLEX-2 (0.645).

Deployment: Streamlit Community Cloud runs `app.py` from the GitHub repository's `main` branch and redeploys automatically after
each push.

## 14. Interview material

### 14.1 Verified facts to quote

- Hybrid BM25 + LSA with RRF: **MRR 0.980** vs **0.893** TF-IDF baseline; Hit@1 **96% vs 80%**; Hit@3 **100%** for both;
  **25** hand-labelled questions. Reproduce with `python -m flame.evaluate`.
- BM25 k1 = 1.5, b = 0.75; LSA 16 dimensions; RRF k = 60; top 5 records to Gemini; temperature 0.2; model gemini-2.5-flash.
- **276** real NASA PSI test rows ingested from 2 files; **2 of 20** records verified; 2 files skipped with reasons.
- **6** pressure units (kPa, MPa, bar, atm, mmHg, torr) and 3 flow units converted; 3 encodings tried.
- **40** header variants mapped correctly; **18** unit tests; CI on every push.
- Ranking: 3 terms, weights 0.45 / 0.35 / 0.2, score always in [0, 1].
- Coverage finding: best solid-material atmosphere fit for the Moon base is **0.25**.
- About **740** lines of Python (app + package), plus 172 lines of tests.

### 14.2 Honest-claim rules (what NOT to claim)

- Don't say the model was "trained" or "fine-tuned". Nothing is trained; LSA is fitted (an SVD) on 20 records.
- Don't say the citation check "prevents" or "eliminates" hallucination. It **flags** citations that weren't retrieved.
- Don't say "real NASA data" for the whole dataset. Say "20 curated records, 2 updated with real NASA PSI measurements (276 rows)".
- Don't say TF-IDF, SVD or cosine similarity were implemented by hand: they come from scikit-learn. BM25, RRF, the importer
  rules, the ranking formula and the citation check were written in the project.
- Don't present 0.980 MRR as production accuracy. It is 25 self-labelled questions; the difference vs baseline is 4 questions
  moving up.
- Don't claim it uses embeddings, a vector database, LangChain, or agents. It doesn't.
- Don't claim a user study, deployment metrics or physics modelling.
- The hosted app answers in offline mode unless a Gemini key is configured.

### 14.3 Likely questions with short model answers

1. **Walk me through the project.**
   It's a Streamlit dashboard over 20 NASA ISS fire experiments. An importer cleans real NASA CSV tables and updates records
   with measured conditions; a deterministic model ranks experiments for a habitat; a hybrid BM25 + LSA search, fused with
   RRF, retrieves records that Gemini answers from with checked citations.
2. **Why BM25 and LSA together?**
   BM25 is strong on exact words but misses paraphrases; LSA matches related words but can be fuzzy. On the benchmark LSA
   alone had Hit@1 96% but missed one question from its top 3; BM25 had 100% Hit@3. Fused, we got 96% and 100%.
3. **What is RRF and why not average the scores?**
   Each ranker contributes 1/(60 + rank). BM25 scores are unbounded and cosine is 0–1, so averaging would let BM25 dominate;
   ranks are comparable without calibration.
4. **Explain BM25's k1 and b.**
   k1 = 1.5 limits how much repeating a word helps (saturation). b = 0.75 controls how much long documents are penalised.
   IDF gives rare words more weight.
5. **What does LSA actually do?**
   It builds a TF-IDF word-by-record matrix and uses truncated SVD to keep 16 directions of co-occurring words. Records and
   queries are compared in that 16-dimensional space by cosine similarity, so related words can match.
6. **What is MRR and how did you get 0.980?**
   Mean of 1/(rank of first correct). Hybrid: 24 questions correct at rank 1 and 1 at rank 2 → (24 + 0.5)/25 = 0.98.
   TF-IDF: 20 first, 4 second, 1 third → 0.893.
7. **Is a 25-question benchmark enough?**
   No, not for absolute accuracy: it's small and I labelled it. It's enough to compare methods on the same questions
   reproducibly, and the labels were fixed before running methods. More data would be the next step.
8. **How do you handle hallucinations?**
   Gemini only sees the 5 retrieved records, temperature 0.2, and must cite ids in brackets. A regex extracts every citation
   and flags any id not retrieved. It doesn't check that a cited record supports the claim.
9. **What happens without an API key or if Gemini fails?**
   It falls back to a template answer from the same retrieved records, so the app never breaks.
10. **Why is the ranking not done by the LLM?**
    For reproducibility and explainability: same inputs, same result, each term visible, works offline.
11. **Explain the atmosphere score.**
    exp(−sqrt((ΔO2/10)² + (ΔP/4)²)): distance outside the tested range, scaled so 10 oxygen points ≈ 4 psi, mapped to (0, 1].
    BASS for the Moon base: ΔO2 = 9, ΔP = 4.5 → 0.24.
12. **What was hard about the NASA data?**
    Different column names (Material vs Sample Number), units (mmHg, mole fractions), text cells like "21.5 - 21.7", a
    Windows-encoded file that broke UTF-8 reading, and names like SAFFIRE-1 vs Saffire-I. Each has a rule and a test.
13. **Why only CSV?**
    PSI publishes the experimental tables as CSV; supporting Excel/PDF added dependencies without new data.
14. **Why no gravity term?**
    PSI has no partial-gravity combustion data, so any gravity weighting would be a guess.
15. **What would you improve?**
    A larger, independently labelled benchmark; neural embeddings compared against LSA on it; checking that cited records
    support each claim; per-test (not min/max box) coverage; ingesting more PSI tables.

## 15. Dependencies (`requirements.txt`)

```
streamlit==1.66.1
pandas>=2.2
plotly>=5.24
scikit-learn>=1.5
google-genai>=1.0
pytest>=8.0
```

numpy is used directly in `search.py` and the tests; it is installed as a dependency of pandas and scikit-learn.

---

# PART 2: COMPLETE SOURCE CODE

Files are in data-flow order: data loading → ingestion → ranking → search → assistant → UI → evaluation → tests → data →
configuration.

**Left out and why.** `.streamlit/secrets.toml` holds the Gemini API key (secret). `notes/` holds the owner's private notes.
`.venv/`, `__pycache__/`, `.pytest_cache/`, `.git/` and `.claude/` are generated or tool folders. `flame/__init__.py` and
`data/resources/.gitkeep` are empty. `LICENSE` is the standard MIT text. `README.md`, `docs/GUIDE.md` and
`docs/HOW_IT_WORKS.md` are replaced by Part 1. The four NASA PSI CSVs are raw data (~32 KB of numbers); they are summarised
below with their header and first rows instead of in full.

## `flame/data.py`

```python
"""Load and validate the investigation and habitat datasets."""
import json
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
RESOURCES_DIR = DATA_DIR / "resources"  # NASA PSI experimental tables (CSV)
REQUIRED_FIELDS = ["id", "name", "family", "hardware", "year", "fuel_phase", "fuels",
                   "objective", "conditions", "measurements", "key_findings", "safety_pillars"]
RANGES = ("o2_pct", "pressure_psi", "flow_cm_s")


def _read(name: str) -> dict:
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def validate(records: list[dict]) -> None:
    """Fail fast with a clear message if a record is malformed."""
    ids = set()
    for r in records:
        missing = [k for k in REQUIRED_FIELDS if k not in r]
        if missing:
            raise ValueError(f"{r.get('id', '?')}: missing fields {missing}")
        if r["id"] in ids:
            raise ValueError(f"duplicate id {r['id']}")
        ids.add(r["id"])
        for key in RANGES:
            if r["conditions"][key][0] > r["conditions"][key][1]:
                raise ValueError(f"{r['id']}: {key} range is reversed")


def load_investigations() -> list[dict]:
    records = _read("investigations.json")["investigations"]
    validate(records)
    return records


def load_habitats() -> list[dict]:
    return _read("habitats.json")["habitats"]


def load_dataset() -> tuple[list[dict], dict]:
    """Seed investigations, with condition ranges replaced by measured values from data/resources/ CSVs."""
    from flame.importer import load_resources, merge_tests

    resources = load_resources(RESOURCES_DIR)
    records = merge_tests(load_investigations(), resources["tests"])
    validate(records)
    return records, resources


def to_dataframe(records: list[dict]) -> pd.DataFrame:
    """Flatten records into one row per investigation (tables, charts and CSV export)."""
    rows = []
    for r in records:
        c = r["conditions"]
        rows.append({
            **{k: r[k] for k in ("id", "name", "family", "hardware", "year", "fuel_phase")},
            "fuels": ", ".join(r["fuels"]),
            "o2_min": c["o2_pct"][0], "o2_max": c["o2_pct"][1],
            "p_min_psi": c["pressure_psi"][0], "p_max_psi": c["pressure_psi"][1],
            "flow_min_cm_s": c["flow_cm_s"][0], "flow_max_cm_s": c["flow_cm_s"][1],
            "diluents": ", ".join(c["diluents"]),
            **r["safety_pillars"],
            "measurements": ", ".join(r["measurements"]),
            "verified": r.get("verified", False),
            "n_tests": r.get("n_tests", 0),
        })
    return pd.DataFrame(rows)


def record_text(r: dict) -> str:
    """All searchable text of one record, used by search and the AI assistant."""
    c = r["conditions"]
    lists = [r["fuels"], r.get("variables", []), r["measurements"], r["key_findings"], r.get("earth_applications", [])]
    return " ".join([
        r["id"], r["name"], r["family"], r["hardware"], r["fuel_phase"], r.get("sample_geometry", ""), r["objective"],
        *(" ".join(x) for x in lists),
        f"oxygen {c['o2_pct'][0]}-{c['o2_pct'][1]} percent",
        f"pressure {c['pressure_psi'][0]}-{c['pressure_psi'][1]} psi",
        f"flow {c['flow_cm_s'][0]}-{c['flow_cm_s'][1]} cm/s",
        "diluents " + " ".join(c["diluents"]),
    ])
```

## `flame/importer.py`

```python
"""Import NASA PSI experimental tables (CSV) dropped into data/resources/.

Each CSV becomes per-test rows with oxygen, pressure and flow, grouped by investigation, and those rows replace
the matching record's approximate condition ranges with measured ones.

Column names are matched loosely ("O2 (%)", "Oxygen mole fraction", "Pressure [kPa]") and units are converted
to %, psi and cm/s. Files that cannot be used are reported as skipped instead of crashing the app.
"""
import re
from pathlib import Path

import pandas as pd

RANGES = ("o2_pct", "pressure_psi", "flow_cm_s")

# Standard column -> words that identify it in a messy header, strongest keyword first.
# "o" is a deliberate last resort for element-composition headers such as "O ... mole fraction" (PSI FLEX).
ALIASES = {
    "investigation": ["investigation", "experiment", "payload", "project", "study"],
    "fuel": ["fuel", "material", "sample"],
    "o2_pct": ["o2", "oxygen", "xo2", "o"],
    "pressure_psi": ["pressure", "press"],
    "flow_cm_s": ["flow", "velocity", "speed"],
    "objective": ["objective", "description", "summary"],
}
# Unit found in the header -> factor to psi / cm/s. Order matters: "cm/s" must be tested before "m/s".
UNITS = {
    "pressure_psi": [("kpa", 1 / 6.895), ("mpa", 145.04), ("bar", 14.504), ("atm", 14.696),
                     ("mmhg", 0.0193368), ("torr", 0.0193368)],
    "flow_cm_s": [("mm/s", 0.1), ("cm/s", 1.0), ("m/s", 100.0)],
}


_NUMBER = re.compile(r"[-+]?\d*\.?\d+")


def _norm(text) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip()


def _cell_number(value) -> float:
    """Pull a number out of a messy cell: '21.5 - 21.7' -> 21.6, '~ 21.5' -> 21.5, '<10' -> 10.

    Real PSI tables record conditions as text ranges or approximations, so the mean of the numbers
    found in the cell is used as that test's representative value.
    """
    nums = _NUMBER.findall(str(value))
    return sum(float(n) for n in nums) / len(nums) if nums else float("nan")


def match_columns(columns) -> dict:
    """Map our standard names to the actual column names found in a table.

    Each alias list is ordered strongest keyword first, so a 'Material' column wins the fuel slot over a
    'Sample Number' column (both contain a keyword, but 'material' outranks the weaker 'sample').
    """
    words = {c: set(_norm(c).split()) for c in columns}
    found = {}
    for std, keywords in ALIASES.items():
        for kw in keywords:
            col = next((c for c in columns if c not in found.values() and kw in words[c]), None)
            if col is not None:
                found[std] = col
                break
    return found


def unit_factor(std: str, header: str) -> float:
    tokens, compact = _norm(header).split(), str(header).lower().replace(" ", "")
    for unit, factor in UNITS.get(std, []):
        if (unit in compact) if "/" in unit else (unit in tokens):
            return factor
    return 1.0  # already psi / cm/s


def normalize_table(df: pd.DataFrame, source: str) -> pd.DataFrame:
    """Standard columns: investigation, fuel, o2_pct, pressure_psi, flow_cm_s, objective, source."""
    cols = match_columns(df.columns)
    out = pd.DataFrame(index=df.index)
    out["investigation"] = df[cols["investigation"]].astype(str) if "investigation" in cols else Path(source).stem
    out["fuel"] = df[cols["fuel"]].astype(str) if "fuel" in cols else ""
    for std in RANGES:
        out[std] = df[cols[std]].map(_cell_number) * unit_factor(std, cols[std]) if std in cols else float("nan")
    # Physical sanity: O2 and pressure must be positive, so 0 means "not recorded" (flow of 0 is valid).
    for std in ("o2_pct", "pressure_psi"):
        out.loc[out[std] <= 0, std] = float("nan")
    if out["o2_pct"].max() <= 1.0:  # given as a mole fraction
        out["o2_pct"] *= 100
    out["objective"] = df[cols["objective"]].astype(str) if "objective" in cols else ""
    out["source"] = Path(source).name
    return out.dropna(subset=list(RANGES), how="all")


def read_csv(path: Path) -> pd.DataFrame:
    """Read a CSV whatever its delimiter or encoding.

    sep=None lets pandas sniff , ; or tab. NASA exports vary in encoding: utf-8-sig strips a BOM, and cp1252
    handles Windows characters such as the en-dash in PSI-69 (FLEX). latin-1 accepts any byte, so it never fails.
    """
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return pd.read_csv(path, sep=None, engine="python", encoding=enc)
        except UnicodeDecodeError:
            continue
    return pd.read_csv(path, sep=None, engine="python", encoding="latin-1")


def load_resources(folder: Path) -> dict:
    """Read every CSV in `folder`. Returns {"tests": DataFrame of per-test rows, "skipped": [(file, reason)]}.

    A CSV without any oxygen, pressure or flow column (for example a test log) is skipped with a reason.
    """
    tests, skipped = [], []
    for path in sorted(p for p in Path(folder).rglob("*") if p.is_file() and not p.name.startswith(".")):
        if path.suffix.lower() != ".csv":
            skipped.append((path.name, f"not a CSV file ({path.suffix or 'no extension'})"))
            continue
        try:
            table = normalize_table(read_csv(path), path.name)
        except Exception as e:  # never let one bad file break the dashboard
            skipped.append((path.name, f"{type(e).__name__}: {e}"))
            continue
        if table.empty:
            skipped.append((path.name, "no oxygen, pressure or flow values"))
        else:
            tests.append(table)
    columns = ["investigation", "fuel", *RANGES, "objective", "source"]
    return {"tests": pd.concat(tests, ignore_index=True) if tests else pd.DataFrame(columns=columns),
            "skipped": skipped}


ROMAN = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6", "vii": "7", "viii": "8"}


def _fold(text) -> str:
    """Normalise an investigation name for matching: lowercase, drop punctuation, fold roman numerals.

    So 'SAFFIRE-1' (PSI) and 'Saffire-I' (dataset) both become 'saffire1'.
    """
    return "".join(ROMAN.get(t, t) for t in re.findall(r"[a-z]+|\d+", str(text).lower()))


def _match_record(inv: str, lookup: dict) -> dict | None:
    """Find the dataset record an imported investigation belongs to, by exact fold or by the longest
    known id/name embedded in it (handles 'PSI-98_Experimental table_SAFFIRE-1' -> Saffire-I)."""
    folded = _fold(inv)
    if folded in lookup:
        return lookup[folded]
    hits = [(k, v) for k, v in lookup.items() if len(k) >= 4 and k in folded]
    return max(hits, key=lambda kv: len(kv[0]))[1] if hits else None


def merge_tests(records: list[dict], tests: pd.DataFrame) -> list[dict]:
    """Update records with condition ranges measured from imported test rows.

    Rows whose investigation matches an existing id/name (ignoring case, punctuation and roman/arabic
    numerals, including a name embedded in the file name) update that record and mark it verified.
    Unknown investigations become new, minimal records so they still appear in every tab.
    """
    lookup = {_fold(r[f]): r for r in records for f in ("id", "name")}
    merged = {r["id"]: r for r in records}
    for inv, group in tests.groupby("investigation"):
        known = [v for v in group["objective"] if v and v != "nan"]
        rec = _match_record(inv, lookup) or {
            "id": str(inv), "name": str(inv), "family": "Imported", "hardware": "unknown", "year": 0,
            "fuel_phase": "unknown", "fuels": sorted({f for f in group["fuel"] if f and f != "nan"}),
            "objective": known[0] if known else f"Imported from {', '.join(group['source'].unique())}.",
            "conditions": {k: [0, 0] for k in RANGES} | {"diluents": []},
            "measurements": [], "key_findings": [],
            "safety_pillars": {"prevention": 1, "detection": 1, "suppression": 1},
        }
        rec = {**rec, "conditions": dict(rec["conditions"]), "verified": True, "n_tests": len(group)}
        for col in RANGES:
            vals = group[col].dropna()
            if not vals.empty:
                rec["conditions"][col] = [round(float(vals.min()), 2), round(float(vals.max()), 2)]
        merged[rec["id"]] = rec
    return list(merged.values())


if __name__ == "__main__":
    # Quick terminal preview of what data/resources/ would load, without starting Streamlit.
    #   python -m flame.importer
    from flame.data import RESOURCES_DIR, load_investigations

    res = load_resources(RESOURCES_DIR)
    tests, skipped = res["tests"], res["skipped"]
    print(f"Scanning {RESOURCES_DIR}\n")
    print(f"Test rows:      {len(tests)}")
    print(f"Investigations: {tests['investigation'].nunique() if not tests.empty else 0}"
          f" {sorted(tests['investigation'].unique()) if not tests.empty else ''}")
    print(f"Skipped:        {len(skipped)}")
    for name, reason in skipped:
        print(f"  - {name}: {reason}")
    if not tests.empty:
        seed = load_investigations()
        lookup = {_fold(r[f]): r for r in seed for f in ("id", "name")}
        mapped = {str(i): (_match_record(i, lookup) or {}).get("id") for i in tests["investigation"].unique()}
        for src, dest in mapped.items():
            print(f"  {src!r} -> {dest if dest else 'NEW record'}")
        print("\nTest table preview:")
        print(tests.to_string(index=False, max_rows=20))
```

## `flame/ranking.py`

```python
"""Transparent relevance ranking of investigations for a target crew habitat.

score = (w_pillar * pillar_fit      (does it study what you care about: prevention / detection / suppression?)
       + w_atm    * atmosphere_fit  (were tests run near the habitat's O2 % and pressure?)
       + w_fuel   * fuel_fit)       (how representative is the fuel of real cabin fire hazards?)
        / (w_pillar + w_atm + w_fuel)
Every term is in [0, 1] and the weights are normalised, so the score is in [0, 1].
"""
import math

import pandas as pd

# How representative each fuel type is of fires in a crew cabin (solids = clothing, foam, wiring, etc.).
FUEL_RELEVANCE = {"solid": 1.0, "smoke": 0.9, "liquid": 0.6, "gas": 0.5, "dust": 0.4, "unknown": 0.5}

# Scales used to turn "distance outside the tested range" into a 0-1 score.
O2_SCALE_PCT = 10.0      # 10 percentage points outside the range -> score ~0.37
PRESSURE_SCALE_PSI = 4.0

DEFAULT_WEIGHTS = {"pillar": 0.45, "atmosphere": 0.35, "fuel": 0.2}


def _gap(value: float, lo: float, hi: float) -> float:
    """Distance from value to the [lo, hi] interval (0 if inside)."""
    return max(0.0, lo - value, value - hi)


def atmosphere_fit(record: dict, habitat: dict) -> float:
    """1.0 if the habitat's O2 and pressure are inside the tested ranges, decaying with distance outside them.

    Each distance is divided by its scale so 10 points of O2 count the same as 4 psi, then combined as a
    Euclidean distance d and mapped to exp(-d).
    """
    c = record["conditions"]
    d_o2 = _gap(habitat["o2_pct"], *c["o2_pct"]) / O2_SCALE_PCT
    d_p = _gap(habitat["pressure_psi"], *c["pressure_psi"]) / PRESSURE_SCALE_PSI
    return math.exp(-math.hypot(d_o2, d_p))


def pillar_fit(record: dict, priorities: dict) -> float:
    """Weighted average of the 0-3 pillar scores using the user's priorities."""
    total = sum(priorities.values()) or 1.0
    s = sum(record["safety_pillars"][k] * v for k, v in priorities.items())
    return s / (3.0 * total)


def explain(record: dict, habitat: dict) -> str:
    """One-line, human-readable reason for the atmosphere score."""
    c = record["conditions"]
    o2_lo, o2_hi = c["o2_pct"]
    p_lo, p_hi = c["pressure_psi"]
    notes = []
    if o2_lo <= habitat["o2_pct"] <= o2_hi:
        notes.append(f"O2 {habitat['o2_pct']:g}% inside tested {o2_lo}-{o2_hi}%")
    else:
        notes.append(f"O2 tested {o2_lo}-{o2_hi}% vs target {habitat['o2_pct']:g}% (extrapolation)")
    if p_lo <= habitat["pressure_psi"] <= p_hi:
        notes.append("pressure covered")
    else:
        notes.append(f"pressure tested {p_lo}-{p_hi} psi vs {habitat['pressure_psi']:g} psi")
    return "; ".join(notes)


def rank(records: list[dict], habitat: dict, priorities: dict, weights: dict | None = None) -> pd.DataFrame:
    w = weights or DEFAULT_WEIGHTS
    w_sum = sum(w.values()) or 1.0  # normalise, so the sidebar sliders need not add up to 1
    rows = []
    for r in records:
        parts = {
            "pillar": pillar_fit(r, priorities),
            "atmosphere": atmosphere_fit(r, habitat),
            "fuel": FUEL_RELEVANCE.get(r["fuel_phase"], 0.5),
        }
        score = sum(w[k] * parts[k] for k in parts) / w_sum
        rows.append({"id": r["id"], "name": r["name"], "fuel_phase": r["fuel_phase"],
                     "score": round(score, 3), **{k: round(v, 2) for k, v in parts.items()},
                     "why": explain(r, habitat)})
    return pd.DataFrame(rows).sort_values("score", ascending=False).reset_index(drop=True)


def coverage_gaps(records: list[dict], habitats: list[dict]) -> pd.DataFrame:
    """For each habitat and fuel phase: does any investigation cover its atmosphere?"""
    rows = []
    for h in habitats:
        for phase in sorted({r["fuel_phase"] for r in records}):
            group = [r for r in records if r["fuel_phase"] == phase]
            best = max(group, key=lambda r: atmosphere_fit(r, h))
            rows.append({"habitat": h["name"], "fuel_phase": phase,
                         "best_fit": round(atmosphere_fit(best, h), 2), "best_investigation": best["id"]})
    return pd.DataFrame(rows)
```

## `flame/search.py`

```python
"""Hybrid search: BM25 (keywords) + LSA (meaning) fused with Reciprocal Rank Fusion.

* BM25 - classic search-engine ranking: rewards rare query words, saturates repeated words, normalises length.
* LSA  - Latent Semantic Analysis: TF-IDF vectors compressed with TruncatedSVD, so documents using related
         words ("extinguish" / "suppression") end up close together.
* RRF  - Reciprocal Rank Fusion: score = sum over rankers of 1 / (k + rank). Merges rankings without having
         to calibrate their very different score scales.
"""
import math
import re
from collections import Counter

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from flame.data import record_text

RRF_K = 60  # standard constant from the original RRF paper (Cormack et al., 2009)


def tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in ENGLISH_STOP_WORDS]


class BM25:
    """Okapi BM25 with the usual parameters k1=1.5, b=0.75."""

    def __init__(self, texts: list[str], k1: float = 1.5, b: float = 0.75):
        self.docs = [Counter(tokenize(t)) for t in texts]
        self.lengths = [sum(d.values()) for d in self.docs]
        self.avg_len = sum(self.lengths) / len(self.docs)
        df = Counter(word for d in self.docs for word in d)
        n = len(self.docs)
        self.idf = {w: math.log(1 + (n - f + 0.5) / (f + 0.5)) for w, f in df.items()}
        self.k1, self.b = k1, b

    def scores(self, query: str) -> np.ndarray:
        out = np.zeros(len(self.docs))
        for w in set(tokenize(query)) & self.idf.keys():
            for i, d in enumerate(self.docs):
                tf = d.get(w, 0)
                norm = self.k1 * (1 - self.b + self.b * self.lengths[i] / self.avg_len)
                out[i] += self.idf[w] * tf * (self.k1 + 1) / (tf + norm)
        return out


class VectorRanker:
    """TF-IDF + cosine similarity. With `dims`, the vectors are first reduced by TruncatedSVD = LSA."""

    def __init__(self, texts: list[str], dims: int | None = None):
        self.vec = TfidfVectorizer(stop_words="english", sublinear_tf=True, ngram_range=(1, 1 if dims else 2))
        matrix = self.vec.fit_transform(texts)
        self.svd = TruncatedSVD(min(dims, len(texts) - 1), random_state=0) if dims else None
        self.matrix = self.svd.fit_transform(matrix) if self.svd else matrix

    def scores(self, query: str) -> np.ndarray:
        q = self.vec.transform([query])
        return cosine_similarity(self.svd.transform(q) if self.svd else q, self.matrix)[0]


def rrf(rankings: list[np.ndarray], k: int = RRF_K) -> np.ndarray:
    """Fuse several score arrays by rank. Items a ranker scores 0 get no credit from it."""
    fused = np.zeros(len(rankings[0]))
    for scores in rankings:
        for rank, i in enumerate(np.argsort(-scores), start=1):
            if scores[i] > 0:
                fused[i] += 1 / (k + rank)
    return fused


class SearchIndex:
    """Hybrid search over investigation records. method = 'hybrid' (default), 'bm25', 'lsa' or 'tfidf' (baseline)."""

    def __init__(self, records: list[dict]):
        texts = [record_text(r) for r in records]
        self.items = records
        self.rankers = {"bm25": BM25(texts), "tfidf": VectorRanker(texts)}
        if len(texts) >= 3:  # SVD needs a few documents to find latent topics
            self.rankers["lsa"] = VectorRanker(texts, dims=16)

    def scores(self, query: str, method: str) -> np.ndarray:
        if method != "hybrid":
            return self.rankers[method].scores(query)
        parts = [self.rankers[m].scores(query) for m in ("bm25", "lsa") if m in self.rankers]
        return rrf(parts) if len(parts) > 1 else parts[0]

    def search(self, query: str, k: int = 5, method: str = "hybrid") -> list[tuple[dict, float]]:
        """Top-k (record, score) pairs with score > 0. Hybrid scores are RRF values (max ~0.033)."""
        if not query.strip():
            return []
        s = self.scores(query, method)
        return [(self.items[i], float(s[i])) for i in np.argsort(-s)[:k] if s[i] > 0]
```

## `flame/assistant.py`

```python
"""AI assistant: retrieval-augmented answers over the investigation dataset.

1. Retrieve the most relevant investigations with hybrid search (flame/search.py).
2. If GEMINI_API_KEY is set, ask Gemini to answer using ONLY those retrieved records.
3. Citation guardrail: every [citation] in the answer must refer to a retrieved record; others are flagged.
4. Without a key (or on any API error) return an offline, template-based summary of the retrieved records.
"""
import json
import os
import re

DEFAULT_MODEL = "gemini-2.5-flash"

SYSTEM_PROMPT = (
    "You are a spacecraft fire-safety research assistant. Answer using ONLY the NASA "
    "microgravity combustion investigation records provided. Cite investigation IDs in "
    "square brackets, e.g. [BASS-II]. Be concise (under 200 words), use bullet points, and "
    "say clearly when the records do not cover something (for example partial gravity or "
    "oxygen levels outside the tested ranges). Records with verified=false have approximate "
    "condition values."
)


def _compact(record: dict) -> dict:
    """The fields of a record worth sending to the model (keeps the prompt short)."""
    keep = ["id", "name", "hardware", "fuel_phase", "fuels", "objective", "conditions",
            "variables", "measurements", "key_findings", "verified"]
    return {k: record[k] for k in keep if k in record}


def offline_answer(question: str, hits: list[tuple[dict, float]]) -> str:
    """Template answer built from the retrieved records, used when no language model is available."""
    if not hits:
        return "No matching investigations found. Try other keywords (e.g. 'oxygen', 'smoke', 'extinguish')."
    lines = [f"**Most relevant investigations for:** _{question}_\n"]
    for r, _ in hits:
        c = r["conditions"]
        finding = r["key_findings"][0] if r["key_findings"] else r["objective"]
        lines.append(
            f"- **[{r['id']}] {r['name']}**: {r['objective']}  \n"
            f"  O2 {c['o2_pct'][0]}–{c['o2_pct'][1]}%, {c['pressure_psi'][0]}–{c['pressure_psi'][1]} psi. "
            f"Key finding: {finding}"
        )
    lines.append("\n_Offline mode: add a GEMINI_API_KEY for AI-written answers._")
    return "\n".join(lines)


def check_citations(text: str, hits: list[tuple[dict, float]]) -> list[str]:
    """Return citations in `text` that do not match any retrieved record (possible hallucinations)."""
    allowed = {r["id"].lower() for r, _ in hits}
    bad = []
    for cited in re.findall(r"\[([^\[\]]+)\]", text):
        parts = [p.strip().lower() for p in cited.split(",")]  # handles "[BASS, BASS-II]"
        bad += [p for p in parts if p and p not in allowed]
    return bad


def ai_available() -> bool:
    return bool(os.environ.get("GEMINI_API_KEY"))


def answer(question: str, hits: list[tuple[dict, float]]) -> str:
    """Answer a question from the retrieved records; falls back to offline mode on any API problem."""
    if not ai_available() or not hits:
        return offline_answer(question, hits)
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        context = json.dumps({"records": [_compact(r) for r, _ in hits]}, indent=1)
        response = client.models.generate_content(
            model=os.environ.get("GEMINI_MODEL", DEFAULT_MODEL),
            contents=f"Context:\n{context}\n\nQuestion: {question}",
            config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT, temperature=0.2),
        )
        text = response.text or ""
        if not text:
            return offline_answer(question, hits)
        unsupported = check_citations(text, hits)
        if unsupported:
            text += f"\n\n_Citation check: {', '.join(sorted(set(unsupported)))} not in retrieved sources - verify._"
        return text
    except Exception as e:  # network, quota, bad key... keep the app usable
        return offline_answer(question, hits) + f"\n\n_AI call failed ({type(e).__name__}); showing offline answer._"
```

## `app.py`

```python
"""Flame in Freefall - fire safety insights from NASA microgravity combustion data.

Run with:  streamlit run app.py
"""
import os

import plotly.graph_objects as go
import streamlit as st

from flame import assistant
from flame.data import load_dataset, load_habitats, to_dataframe
from flame.ranking import DEFAULT_WEIGHTS, coverage_gaps, rank
from flame.search import SearchIndex

st.set_page_config(page_title="Flame in Freefall", layout="wide")

# Copy keys from .streamlit/secrets.toml (or Streamlit Cloud secrets) into the environment for the assistant.
try:
    for key in ("GEMINI_API_KEY", "GEMINI_MODEL"):
        if key in st.secrets:
            os.environ.setdefault(key, st.secrets[key])
except Exception:  # no secrets file: offline mode
    pass


@st.cache_resource
def load():
    """Load everything once per session: records (with PSI data merged in), habitats, a flat table, search index."""
    records, resources = load_dataset()
    return records, resources, load_habitats(), to_dataframe(records), SearchIndex(records)


records, resources, habitats, df, index = load()
by_id = {r["id"]: r for r in records}

# ---------- Sidebar: mission profile ----------
st.sidebar.header("Mission profile")
habitat = st.sidebar.selectbox("Target habitat", habitats, index=2, format_func=lambda h: h["name"])
st.sidebar.caption(f"{habitat['o2_pct']}% O2 · {habitat['pressure_psi']} psi · {habitat['gravity_g']} g  \n{habitat['notes']}")

st.sidebar.subheader("Fire safety priority")
priorities = {
    "prevention": st.sidebar.slider("Prevention (flammability)", 0, 3, 3),
    "detection": st.sidebar.slider("Detection (smoke)", 0, 3, 1),
    "suppression": st.sidebar.slider("Suppression (extinguishing)", 0, 3, 2),
}
with st.sidebar.expander("Ranking weights"):
    weights = {k: st.slider(k.capitalize(), 0.0, 1.0, v, 0.05) for k, v in DEFAULT_WEIGHTS.items()}

st.sidebar.markdown("---")
st.sidebar.caption(f"AI assistant: {'Gemini (online)' if assistant.ai_available() else 'offline mode'}")
st.sidebar.caption(f"NASA PSI data: {len(resources['tests'])} test rows · {len(resources['skipped'])} files skipped")
if st.sidebar.button("Reload data/resources"):
    st.cache_resource.clear()
    st.rerun()

# ---------- Header ----------
st.title("Flame in Freefall")
st.write("Rank and interpret NASA microgravity combustion investigations for crew fire safety.")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Investigations", len(records))
c2.metric("Verified from PSI data", int(df["verified"].sum()),
          help="Records whose condition ranges were replaced by measured values from data/resources/.")
c3.metric("Max O2 tested", f"{df['o2_max'].max():g}%")
c4.metric("Crew atmospheres", len(habitats))

tab_rank, tab_map, tab_ask = st.tabs(["Rank", "Atmosphere gaps", "Ask"])

# ---------- Rank ----------
with tab_rank:
    st.subheader(f"Most relevant investigations for: {habitat['name']}")
    ranked = rank(records, habitat, priorities, weights)
    st.dataframe(
        ranked, hide_index=True, width="stretch",
        column_config={"score": st.column_config.ProgressColumn("score", min_value=0, max_value=1, format="%.2f")},
    )
    st.caption("score = weighted average of pillar fit, atmosphere fit and fuel relevance (each 0–1). "
               "Adjust in the sidebar.")
    top = by_id[ranked.iloc[0]["id"]]
    with st.expander(f"Top pick: {top['name']}", expanded=True):
        st.write(top["objective"])
        for f in top["key_findings"]:
            st.markdown(f"- {f}")

    st.markdown("**All investigations**")
    phases = sorted(df.fuel_phase.unique())
    picked = st.multiselect("Fuel type", phases, default=phases)
    view = df[df.fuel_phase.isin(picked)]
    st.dataframe(view, hide_index=True, width="stretch")
    st.download_button("Download CSV", view.to_csv(index=False), "investigations.csv", "text/csv")
    for name, reason in resources["skipped"]:
        st.caption(f"Skipped data/resources/{name}: {reason}")

# ---------- Atmosphere map ----------
with tab_map:
    st.subheader("Tested oxygen / pressure envelopes vs crew atmospheres")
    fig = go.Figure()
    colors = {"solid": "#d62728", "liquid": "#1f77b4", "gas": "#2ca02c", "smoke": "#7f7f7f", "dust": "#bcbd22"}
    for r in records:
        # Pad every box slightly so single-condition tests (zero-width ranges) are still visible.
        (o_lo, o_hi), (p_lo, p_hi) = r["conditions"]["o2_pct"], r["conditions"]["pressure_psi"]
        o_lo, o_hi, p_lo, p_hi = o_lo - 0.5, o_hi + 0.5, p_lo - 0.2, p_hi + 0.2
        fig.add_trace(go.Scatter(
            x=[o_lo, o_hi, o_hi, o_lo, o_lo], y=[p_lo, p_lo, p_hi, p_hi, p_lo], fill="toself",
            mode="lines", opacity=0.35, line=dict(color=colors.get(r["fuel_phase"], "#9467bd")), name=r["id"],
            legendgroup=r["fuel_phase"], hovertemplate=f"{r['id']} ({r['fuel_phase']})<extra></extra>"))
    fig.add_trace(go.Scatter(
        x=[h["o2_pct"] for h in habitats], y=[h["pressure_psi"] for h in habitats],
        mode="markers+text", text=[h["name"] for h in habitats], textposition="top center",
        marker=dict(symbol="star", size=16, color="black"), name="Crew atmospheres"))
    fig.update_layout(xaxis_title="Oxygen (% by volume)", yaxis_title="Pressure (psi)", height=550,
                      xaxis=dict(range=[10, 105]), yaxis=dict(range=[0, 46]))
    st.plotly_chart(fig, width="stretch")
    st.caption("Shaded boxes = test envelopes (colour = fuel type). Stars = crew atmospheres.")

    st.markdown("**Coverage by fuel type**: 1.0 means at least one investigation tested that exact atmosphere.")
    gaps = coverage_gaps(records, habitats)
    st.dataframe(gaps.pivot(index="habitat", columns="fuel_phase", values="best_fit"), width="stretch")
    solid = gaps[(gaps.fuel_phase == "solid") & (gaps.habitat == habitat["name"])]
    if not solid.empty and solid.iloc[0]["best_fit"] < 1:
        st.warning(f"No solid-material test covers the {habitat['name']} atmosphere. "
                   "Cabin materials (fabrics, plastics) are the main fire load, so this is a key data gap.")

# ---------- Ask ----------
with tab_ask:
    st.subheader("Ask the data")
    examples = ["Which materials stay flammable at low ventilation speeds?",
                "What do we know about fires at high oxygen like a lunar base?",
                "How was smoke detection studied in microgravity?",
                "Which experiments studied extinguishing fires with CO2 or helium?"]
    question = st.text_input("Question", placeholder=examples[1])
    st.caption("Try: " + " · ".join(examples))
    if question:
        hits = index.search(question, k=5)
        with st.spinner("Thinking..."):
            st.markdown(assistant.answer(question, hits))
        if hits:
            st.caption("Retrieved by hybrid search (BM25 + LSA, fused with RRF): " + ", ".join(r["id"] for r, _ in hits))
```

## `flame/evaluate.py`

```python
"""Measure retrieval quality on the labelled benchmark (tests/benchmark.json).

Run:  python -m flame.evaluate

Hit@k : share of questions where at least one correct investigation is in the top k results.
MRR   : Mean Reciprocal Rank = average of 1 / (rank of the first correct result). 1.0 = always first.
"""
import json
import time
from pathlib import Path

from flame.data import load_investigations
from flame.search import SearchIndex

BENCHMARK = Path(__file__).resolve().parent.parent / "tests" / "benchmark.json"
METHODS = {"tfidf": "TF-IDF (baseline)", "bm25": "BM25", "lsa": "LSA (TruncatedSVD)", "hybrid": "Hybrid BM25 + LSA (RRF)"}


def retrieval_metrics(index: SearchIndex, questions: list[dict], method: str) -> dict:
    hit1 = hit3 = rr = 0.0
    start = time.perf_counter()
    for item in questions:
        ranked = [r["id"] for r, _ in index.search(item["q"], k=50, method=method)]
        first = next((i for i, rid in enumerate(ranked, 1) if rid in item["relevant"]), None)
        if first:
            hit1, hit3, rr = hit1 + (first == 1), hit3 + (first <= 3), rr + 1 / first
    n = len(questions)
    return {"hit@1": hit1 / n, "hit@3": hit3 / n, "mrr": rr / n, "ms": (time.perf_counter() - start) * 1000 / n}


def run() -> dict:
    """Score every method on the same questions. Uses the seed dataset so results are reproducible."""
    questions = json.loads(BENCHMARK.read_text(encoding="utf-8"))["retrieval"]
    index = SearchIndex(load_investigations())
    results = {m: retrieval_metrics(index, questions, m) for m in METHODS}
    results["n_questions"] = len(questions)
    return results


if __name__ == "__main__":
    res = run()
    print(f"Retrieval: {res['n_questions']} labelled questions\n")
    print(f"{'Method':<26}{'Hit@1':>7}{'Hit@3':>7}{'MRR':>8}{'ms/query':>10}")
    for key, label in METHODS.items():
        m = res[key]
        print(f"{label:<26}{m['hit@1']:>7.0%}{m['hit@3']:>7.0%}{m['mrr']:>8.3f}{m['ms']:>10.2f}")
```

## `tests/test_core.py`

```python
"""Run with:  python -m pytest"""
import json
from pathlib import Path

import numpy as np

from flame.assistant import check_citations, offline_answer
from flame.data import load_habitats, load_investigations, to_dataframe
from flame.evaluate import run as run_benchmark
from flame.importer import load_resources, match_columns, merge_tests
from flame.ranking import atmosphere_fit, coverage_gaps, rank
from flame.search import BM25, SearchIndex, rrf

RECORDS = load_investigations()
HABITATS = {h["id"]: h for h in load_habitats()}

MESSY_CSV = """Experiment;Sample material;Oxygen mole fraction;Pressure [kPa];Flow velocity (mm/s)
BASS-II;PMMA;0.17;101.3;50
BASS-II;PMMA;0.19;101.3;120
New Rover Test;Nomex;0.30;70.3;100
"""


def make_resources(folder):
    """A messy semicolon CSV, a CSV log with no numeric conditions and a non-CSV file - like real-world downloads."""
    (folder / "messy_tests.csv").write_text(MESSY_CSV)
    (folder / "test_log.csv").write_text("Date,Operator,Comment\n2011-03-01,Crew,Video downlinked\n")
    (folder / "paper.pdf").write_text("not a table")
    return load_resources(folder)


# ---------- data + ranking ----------
def test_dataset_loads_and_flattens():
    df = to_dataframe(RECORDS)
    assert len(df) == len(RECORDS) >= 15
    assert (df.o2_min <= df.o2_max).all()


def test_atmosphere_fit_is_one_inside_range_and_decays_outside():
    rec = {"conditions": {"o2_pct": [15, 25], "pressure_psi": [10, 15]}}
    assert atmosphere_fit(rec, {"o2_pct": 21, "pressure_psi": 14.7}) == 1.0
    near = atmosphere_fit(rec, {"o2_pct": 30, "pressure_psi": 14.7})
    far = atmosphere_fit(rec, {"o2_pct": 50, "pressure_psi": 14.7})
    assert 1.0 > near > far > 0


def test_rank_scores_bounded_and_sorted():
    ranked = rank(RECORDS, HABITATS["lunar_base"], {"prevention": 1, "detection": 1, "suppression": 1})
    assert ranked.score.between(0, 1).all() and ranked.score.is_monotonic_decreasing


def test_detection_priority_puts_smoke_studies_first():
    ranked = rank(RECORDS, HABITATS["iss"], {"prevention": 0, "detection": 3, "suppression": 0})
    assert ranked.iloc[0]["id"].startswith("SAME")


def test_lunar_solid_gap_is_detected():
    gaps = coverage_gaps(RECORDS, list(HABITATS.values()))
    row = gaps[(gaps.fuel_phase == "solid") & (gaps.habitat == HABITATS["lunar_base"]["name"])]
    assert row.iloc[0]["best_fit"] < 1


# ---------- search + assistant ----------
def test_bm25_prefers_rare_matching_words():
    assert BM25(["oxygen flame flame", "smoke detector particles", "oxygen oxygen"]).scores("smoke particles").argmax() == 1


def test_rrf_rewards_items_ranked_high_by_both():
    assert rrf([np.array([3.0, 2.0, 1.0]), np.array([1.0, 3.0, 2.0])]).argmax() == 1  # 2nd+1st beats 1st+3rd


def test_search_finds_relevant_record():
    hits = SearchIndex(RECORDS).search("smoke particle detector")
    assert hits and hits[0][0]["family"] == "SAME"


def test_offline_answer_mentions_ids():
    assert "[FLEX" in offline_answer("q", SearchIndex(RECORDS).search("extinguish droplet helium"))


def test_citation_guardrail_flags_unretrieved_ids():
    assert check_citations(f"ok [{RECORDS[0]['id']}] bad [Apollo-1]", [(RECORDS[0], 1.0)]) == ["apollo-1"]


def test_hybrid_beats_baseline_on_benchmark():
    res = run_benchmark()
    assert res["hybrid"]["mrr"] >= res["tfidf"]["mrr"] and res["hybrid"]["hit@3"] >= 0.9


# ---------- importer ----------
def test_header_variants_map_to_expected_columns():
    """40 hand-written header variants (tests/benchmark.json), including ones that must map to nothing."""
    spec = json.loads((Path(__file__).parent / "benchmark.json").read_text(encoding="utf-8"))
    wrong = [(h, exp) for h, exp in spec["headers"] if next(iter(match_columns([h])), None) != exp]
    assert not wrong


def test_messy_headers_are_matched():
    cols = match_columns(["Experiment", "Sample material", "Oxygen mole fraction", "Pressure [kPa]", "Flow velocity (mm/s)"])
    assert set(cols) == {"investigation", "fuel", "o2_pct", "pressure_psi", "flow_cm_s"}


def test_resources_load_with_unit_conversion_and_skip_unknown(tmp_path):
    res = make_resources(tmp_path)
    t = res["tests"]
    assert len(t) == 3
    assert t.o2_pct.max() == 30                        # fraction -> %
    assert abs(t.pressure_psi.iloc[0] - 14.69) < 0.05  # kPa -> psi
    assert t.flow_cm_s.max() == 12                     # mm/s -> cm/s
    assert dict(res["skipped"]).keys() == {"paper.pdf", "test_log.csv"}  # reported, not fatal


def test_merge_updates_known_and_adds_new_investigations(tmp_path):
    merged = {r["id"]: r for r in merge_tests(RECORDS, make_resources(tmp_path)["tests"])}
    assert merged["BASS-II"]["conditions"]["o2_pct"] == [17.0, 19.0]
    assert merged["BASS-II"]["verified"] and merged["BASS-II"]["n_tests"] == 2
    assert "New Rover Test" in merged and len(merged) == len(RECORDS) + 1


# ---------- importer: real NASA PSI schema ----------
# Mirrors PSI-98 (Saffire-I): 'Material' not 'Sample Number' is the fuel, O2 is a text range, there is no
# investigation or pressure column, and the experiment name lives in the file name as 'SAFFIRE-1'.
PSI_CSV = (
    "Sample Number ,Material,Sample Thickness (cm),Air Flow (cm/s),Percent O2,Flow Direction \n"
    "S1,SIBAL Fabric,0.37,20,21.5 - 21.7,Concurrent\n"
    "S2,SIBAL Fabric,0.37,20,~ 21.5,Opposed\n"
    "F1C1/F1C2,Pre-test flow visualisation data,,,,\n"
)


def test_psi_fuel_column_beats_sample_number():
    cols = match_columns(["Sample Number ", "Material", "Sample Thickness (cm)", "Air Flow (cm/s)", "Percent O2"])
    assert cols["fuel"] == "Material"                       # 'material' outranks the weaker 'sample'
    assert cols["o2_pct"] == "Percent O2" and cols["flow_cm_s"] == "Air Flow (cm/s)"


def test_psi_text_ranges_parse_and_filename_maps_to_record(tmp_path):
    (tmp_path / "PSI-98_Experimental table_SAFFIRE-1.csv").write_text(PSI_CSV)
    t = load_resources(tmp_path)["tests"]
    assert len(t) == 2                                      # pre-test visualisation row (no numbers) dropped
    assert set(t["fuel"]) == {"SIBAL Fabric"}
    assert abs(t["o2_pct"].min() - 21.5) < 0.01 and abs(t["o2_pct"].max() - 21.6) < 0.01  # '21.5 - 21.7' -> 21.6

    merged = {r["id"]: r for r in merge_tests(RECORDS, t)}
    assert len(merged) == len(RECORDS)                      # mapped onto Saffire-I by file name, no new record
    s = merged["Saffire-I"]
    assert s["conditions"]["o2_pct"] == [21.5, 21.6]
    assert s["conditions"]["pressure_psi"] == [14.7, 14.7]  # kept: the PSI table has no pressure column
    assert s["verified"] and s["n_tests"] == 2


# PSI-69 (FLEX): non-UTF-8 file, pressure in mmHg, oxygen as an 'O ... mole fraction' column, a 0 = missing.
FLEX_CSV = (
    "FLEX Test #,Fuel,Ambient pressure; mmHg,O initial ambient composition; mole fraction,"
    "He initial ambient composition; mole fraction,Test end\n"
    "1,Methanol,760,0.21,0,Extinction\n"
    "2,Heptane,2320,0.34,0.1,Disruption–A\n"          # en-dash -> 0x96 byte in cp1252
    "3,Methanol,0,0.12,0,Extinction\n"
)


def test_psi_flex_encoding_units_and_mole_fraction(tmp_path):
    (tmp_path / "PSI-69_Experimental table_FLEX.csv").write_bytes(FLEX_CSV.encode("cp1252"))
    t = load_resources(tmp_path)["tests"]                   # must not crash on the non-UTF-8 byte
    assert len(t) == 3 and set(t["fuel"]) == {"Methanol", "Heptane"}
    assert t["o2_pct"].min() == 12 and t["o2_pct"].max() == 34    # mole fraction -> %
    assert abs(t["pressure_psi"].max() - 44.86) < 0.1            # mmHg -> psi
    assert t["pressure_psi"].isna().sum() == 1                   # the 0 mmHg row treated as missing

    flex = {r["id"]: r for r in merge_tests(RECORDS, t)}["FLEX"]
    assert flex["conditions"]["o2_pct"] == [12.0, 34.0]
    assert flex["verified"] and flex["n_tests"] == 3
```

## `tests/benchmark.json`

```json
{
  "_note": "Hand-labelled retrieval benchmark. Questions are paraphrased (they avoid investigation names) and labels were fixed BEFORE running any method. 'relevant' = ids that correctly answer the question.",
  "retrieval": [
    {"q": "Which tests measured how big smoke particles are when cabin materials overheat?", "relevant": ["SAME", "SAME-R"]},
    {"q": "How much carbon dioxide or helium is needed to put out burning fuel drops?", "relevant": ["FLEX"]},
    {"q": "First time a large fire was lit inside an actual spacecraft", "relevant": ["Saffire-I", "Saffire-III"]},
    {"q": "Do common cabin materials like Nomex and silicone keep burning in orbit?", "relevant": ["Saffire-II"]},
    {"q": "Minimum oxygen needed for acrylic and fabric to burn at low ventilation", "relevant": ["BASS-II", "BASS"]},
    {"q": "Flames that keep reacting at low temperature after they seem to go out", "relevant": ["FLEX", "CFI", "ACME-CFIG"]},
    {"q": "Can electric fields imitate the effect of gravity on flames?", "relevant": ["ACME-EFIELD"]},
    {"q": "Experiments with the very highest oxygen concentration", "relevant": ["ACME-CFIG", "ACME-FlameDesign"]},
    {"q": "Using gaseous fuel to emulate how a solid material burns", "relevant": ["ACME-BRE"]},
    {"q": "When does a jet flame detach from the nozzle and blow off?", "relevant": ["SLICE"]},
    {"q": "At what flame length does soot start escaping from gas jets?", "relevant": ["SPICE"]},
    {"q": "Checking whether a commercial particle counter works in weightlessness", "relevant": ["DAFT", "DAFT-2"]},
    {"q": "Background dust levels in the station air", "relevant": ["DAFT-2", "DAFT"]},
    {"q": "Burning of fuel blends and groups of neighbouring droplets", "relevant": ["FLEX-2"]},
    {"q": "Benchmark soot measurements to validate CFD models of laminar flames", "relevant": ["ACME-CLD"]},
    {"q": "Spherical flames that go out because they lose heat by radiation", "relevant": ["ACME-sFlame", "FLEX"]},
    {"q": "How to design flames that produce no soot", "relevant": ["ACME-FlameDesign"]},
    {"q": "Is there any data relevant to partial gravity on the Moon or Mars?", "relevant": ["ACME-EFIELD"]},
    {"q": "Improving smoke detectors for future spacecraft", "relevant": ["SAME", "SAME-R"]},
    {"q": "Flame spread over a large cotton and fiberglass sheet", "relevant": ["Saffire-I", "Saffire-III"]},
    {"q": "Putting out fires on solid samples by diluting the air with nitrogen", "relevant": ["BASS", "BASS-II"]},
    {"q": "Decane and dodecane drops burning at elevated pressure", "relevant": ["CFI", "FLEX-2"]},
    {"q": "Which experiments help choose safer materials for crew vehicles?", "relevant": ["Saffire-II", "BASS-II", "BASS", "ACME-BRE"]},
    {"q": "Propane and dimethyl ether burning in an inside-out spherical burner", "relevant": ["ACME-CFIG"]},
    {"q": "Data to validate computer models of how a fire grows at large scale", "relevant": ["Saffire-I", "Saffire-III"]}
  ],
  "headers": [
    ["Experiment", "investigation"], ["Investigation ID", "investigation"], ["payload_name", "investigation"],
    ["Project", "investigation"], ["Study", "investigation"],
    ["Fuel", "fuel"], ["Sample material", "fuel"], ["fuel_type", "fuel"], ["Material Name", "fuel"],
    ["O2 (%)", "o2_pct"], ["Oxygen mole fraction", "o2_pct"], ["XO2", "o2_pct"], ["o2_pct", "o2_pct"],
    ["Ambient Oxygen [%vol]", "o2_pct"], ["O2 concentration", "o2_pct"],
    ["Pressure (psi)", "pressure_psi"], ["Pressure [kPa]", "pressure_psi"], ["chamber_pressure_atm", "pressure_psi"],
    ["Press. (bar)", "pressure_psi"], ["P_total (MPa) pressure", "pressure_psi"],
    ["Flow velocity (mm/s)", "flow_cm_s"], ["flow_cm_s", "flow_cm_s"], ["Air speed (m/s)", "flow_cm_s"],
    ["Forced flow", "flow_cm_s"], ["Velocity cm/s", "flow_cm_s"],
    ["Objective", "objective"], ["Test description", "objective"], ["Summary", "objective"],
    ["Date", null], ["Run number", null], ["Notes", null], ["Video file", null], ["Temperature (K)", null],
    ["Duration (s)", null], ["Operator", null],
    ["Oxygen %", "o2_pct"], ["Total pressure", "pressure_psi"], ["Gas velocity", "flow_cm_s"],
    ["Sample", "fuel"], ["Experiment name", "investigation"]
  ]
}
```

## `data/investigations.json`

```json
{
  "_note": "Seed dataset curated from public NASA descriptions of ISS combustion investigations. Condition ranges and years are APPROXIMATE (verified=false) and must be checked against NASA PSI (https://psi.ssl.nasa.gov) once the official challenge resources are released. Scores 0-3 in safety_pillars are editorial judgements used by the ranking model.",
  "investigations": [
    {
      "id": "BASS",
      "name": "Burning and Suppression of Solids",
      "family": "BASS",
      "hardware": "MSG (SPICE flow duct)",
      "year": 2011,
      "fuel_phase": "solid",
      "fuels": ["PMMA (acrylic)", "cotton-fiberglass fabric (SIBAL)", "paper"],
      "sample_geometry": "flat sheets, rods/cylinders and spheres, a few cm in size",
      "objective": "Measure how solid materials ignite, spread flame and extinguish in microgravity as a function of forced flow speed and oxygen concentration.",
      "conditions": {"o2_pct": [15, 21], "pressure_psi": [14.7, 14.7], "flow_cm_s": [0, 40], "diluents": ["N2"]},
      "variables": ["flow speed", "O2 concentration (N2 dilution)", "sample geometry and thickness"],
      "constants": ["SPICE flow duct", "cabin pressure", "video diagnostics"],
      "measurements": ["color video", "flame spread rate", "extinction flow speed", "sample temperature (thermocouples)"],
      "key_findings": [
        "Many solids burned steadily in microgravity at low flow speeds typical of spacecraft ventilation.",
        "Near-limit flames are weak and blue; they can survive at oxygen levels close to or below normal-gravity limits when low forced flow is present.",
        "Nitrogen dilution and flow reduction extinguished flames, giving data for suppression strategy."
      ],
      "safety_pillars": {"prevention": 3, "detection": 1, "suppression": 2},
      "earth_applications": ["material flammability standards", "fire spread models for vehicles and buildings"],
      "verified": false
    },
    {
      "id": "BASS-II",
      "name": "Burning and Suppression of Solids - II",
      "family": "BASS",
      "hardware": "MSG (SPICE flow duct)",
      "year": 2014,
      "fuel_phase": "solid",
      "fuels": ["PMMA (acrylic)", "cotton-fiberglass fabric (SIBAL)", "Delrin", "paper"],
      "sample_geometry": "thin and thick flat samples, cylinders, spheres",
      "objective": "Extend BASS to more materials and lower oxygen levels to find microgravity flammability limits (limiting oxygen vs. flow speed).",
      "conditions": {"o2_pct": [14, 21], "pressure_psi": [14.7, 14.7], "flow_cm_s": [0, 50], "diluents": ["N2"]},
      "variables": ["flow speed", "O2 concentration", "material and thickness"],
      "constants": ["SPICE flow duct", "cabin pressure"],
      "measurements": ["color video", "flame spread rate", "flammability boundary (O2 vs flow)", "thermocouples"],
      "key_findings": [
        "Mapped flammability boundaries (minimum O2 vs flow speed) for thin and thick solids in microgravity.",
        "At low ventilation speeds some materials remained flammable at lower O2 than in normal-gravity upward-burning tests, suggesting ground tests may not always be conservative.",
        "Data underpins efforts to add microgravity correction to material selection tests."
      ],
      "safety_pillars": {"prevention": 3, "detection": 1, "suppression": 2},
      "earth_applications": ["material flammability standards", "low-flow fire behavior (e.g. ventilated enclosures)"],
      "verified": false
    },
    {
      "id": "Saffire-I",
      "name": "Spacecraft Fire Safety Demonstration I",
      "family": "Saffire",
      "hardware": "Cygnus cargo vehicle (after ISS departure)",
      "year": 2016,
      "fuel_phase": "solid",
      "fuels": ["cotton-fiberglass fabric (SIBAL)"],
      "sample_geometry": "large sheet, about 0.4 m x 0.94 m",
      "objective": "First large-scale fire in a spacecraft: measure flame spread and growth over a large fabric sample in concurrent flow.",
      "conditions": {"o2_pct": [21, 21], "pressure_psi": [14.7, 14.7], "flow_cm_s": [20, 25], "diluents": []},
      "variables": ["single large-scale burn"],
      "constants": ["sample material", "flow speed", "vehicle atmosphere"],
      "measurements": ["video", "flame spread rate", "heat flux", "O2/CO2 and pressure in the vehicle", "temperature"],
      "key_findings": [
        "Demonstrated a large flame in a real spacecraft volume for the first time.",
        "Flame spread and growth reached a limited size rather than growing without bound under the tested flow.",
        "Provided scale-up data to validate fire spread models built from small glovebox tests."
      ],
      "safety_pillars": {"prevention": 3, "detection": 2, "suppression": 1},
      "earth_applications": ["large-scale fire model validation"],
      "verified": false
    },
    {
      "id": "Saffire-II",
      "name": "Spacecraft Fire Safety Demonstration II",
      "family": "Saffire",
      "hardware": "Cygnus cargo vehicle (after ISS departure)",
      "year": 2016,
      "fuel_phase": "solid",
      "fuels": ["Nomex", "PMMA", "silicone", "SIBAL fabric", "other cabin materials (9 samples)"],
      "sample_geometry": "nine smaller samples, about 5 cm x 30 cm",
      "objective": "Test ignition and flammability of a range of spacecraft cabin materials at different flow speeds in a real vehicle.",
      "conditions": {"o2_pct": [21, 21], "pressure_psi": [14.7, 14.7], "flow_cm_s": [20, 25], "diluents": []},
      "variables": ["material", "sample thickness", "flow speed"],
      "constants": ["vehicle atmosphere", "ignition method"],
      "measurements": ["video", "flame spread rate", "self-extinguishment", "gas composition"],
      "key_findings": [
        "Compared which common cabin materials sustain flame and which self-extinguish in microgravity.",
        "Results feed directly into material selection for crewed vehicles."
      ],
      "safety_pillars": {"prevention": 3, "detection": 1, "suppression": 1},
      "earth_applications": ["material selection for aircraft and transit interiors"],
      "verified": false
    },
    {
      "id": "Saffire-III",
      "name": "Spacecraft Fire Safety Demonstration III",
      "family": "Saffire",
      "hardware": "Cygnus cargo vehicle (after ISS departure)",
      "year": 2017,
      "fuel_phase": "solid",
      "fuels": ["cotton-fiberglass fabric (SIBAL)"],
      "sample_geometry": "large sheet, about 0.4 m x 0.94 m",
      "objective": "Repeat the large-scale burn with different flow and ignition conditions to test repeatability and fire growth.",
      "conditions": {"o2_pct": [21, 21], "pressure_psi": [14.7, 14.7], "flow_cm_s": [20, 25], "diluents": []},
      "variables": ["flow direction / ignition location"],
      "constants": ["sample material", "vehicle atmosphere"],
      "measurements": ["video", "flame spread rate", "heat flux", "gas composition", "temperature"],
      "key_findings": [
        "Large-scale flame spread data complementary to Saffire-I.",
        "Showed the effect of flow configuration on fire growth in a vehicle-sized volume."
      ],
      "safety_pillars": {"prevention": 3, "detection": 2, "suppression": 1},
      "earth_applications": ["large-scale fire model validation"],
      "verified": false
    },
    {
      "id": "SAME",
      "name": "Smoke and Aerosol Measurement Experiment",
      "family": "SAME",
      "hardware": "MSG",
      "year": 2008,
      "fuel_phase": "smoke",
      "fuels": ["cellulose (paper)", "silicone rubber", "Teflon (PTFE)", "Kapton", "dibutyl phthalate"],
      "sample_geometry": "small samples heated (overheated, not flaming) on a wire/heater",
      "objective": "Measure the size distribution of smoke particles from overheated spacecraft materials in microgravity to improve smoke detector design.",
      "conditions": {"o2_pct": [21, 21], "pressure_psi": [14.7, 14.7], "flow_cm_s": [0, 5], "diluents": []},
      "variables": ["material", "heating temperature", "smoke aging time"],
      "constants": ["cabin air", "particle instruments"],
      "measurements": ["particle counters (incl. P-Trak)", "ionization detector", "mass/size distribution"],
      "key_findings": [
        "Smoke particle size distributions from overheated materials differ from normal gravity, partly because particles stay near the source and grow longer.",
        "Some smokes would be poorly detected by the original ISS detectors; results inform next-generation detectors."
      ],
      "safety_pillars": {"prevention": 1, "detection": 3, "suppression": 0},
      "earth_applications": ["improved smoke detector design", "early fire warning in aircraft"],
      "verified": false
    },
    {
      "id": "SAME-R",
      "name": "Smoke and Aerosol Measurement Experiment - Reflight",
      "family": "SAME",
      "hardware": "MSG",
      "year": 2016,
      "fuel_phase": "smoke",
      "fuels": ["cellulose", "silicone rubber", "Teflon (PTFE)", "Kapton", "other spacecraft materials"],
      "sample_geometry": "small heated samples",
      "objective": "Reflight of SAME with improved hardware and more conditions to characterize smoke particles for detector requirements.",
      "conditions": {"o2_pct": [21, 21], "pressure_psi": [14.7, 14.7], "flow_cm_s": [0, 5], "diluents": []},
      "variables": ["material", "heating temperature", "aging time"],
      "constants": ["cabin air"],
      "measurements": ["particle counters", "ionization detector", "size distribution"],
      "key_findings": [
        "Expanded smoke particle database for spacecraft materials.",
        "Supports detector specifications for future exploration vehicles."
      ],
      "safety_pillars": {"prevention": 1, "detection": 3, "suppression": 0},
      "earth_applications": ["smoke detector design"],
      "verified": false
    },
    {
      "id": "DAFT",
      "name": "Dust and Aerosol Measurement Feasibility Test",
      "family": "DAFT",
      "hardware": "ISS cabin (handheld)",
      "year": 2006,
      "fuel_phase": "dust",
      "fuels": ["cabin dust / aerosol (no combustion)"],
      "sample_geometry": "ambient cabin air",
      "objective": "Test whether a commercial ultrafine particle counter (also used in SAME) works in microgravity, for later dust/smoke monitoring.",
      "conditions": {"o2_pct": [21, 21], "pressure_psi": [14.7, 14.7], "flow_cm_s": [0, 20], "diluents": []},
      "variables": ["location in cabin", "time"],
      "constants": ["instrument"],
      "measurements": ["ultrafine particle counts (P-Trak)"],
      "key_findings": ["The particle counter worked in microgravity, enabling its use in smoke studies such as SAME."],
      "safety_pillars": {"prevention": 0, "detection": 2, "suppression": 0},
      "earth_applications": ["air quality monitoring"],
      "verified": false
    },
    {
      "id": "DAFT-2",
      "name": "Dust and Aerosol Measurement Feasibility Test 2",
      "family": "DAFT",
      "hardware": "ISS cabin (handheld)",
      "year": 2012,
      "fuel_phase": "dust",
      "fuels": ["cabin dust / aerosol (no combustion)"],
      "sample_geometry": "ambient cabin air",
      "objective": "Follow-up measurements of cabin aerosol background, which sets the noise floor for smoke detection.",
      "conditions": {"o2_pct": [21, 21], "pressure_psi": [14.7, 14.7], "flow_cm_s": [0, 20], "diluents": []},
      "variables": ["location", "time"],
      "constants": ["instrument"],
      "measurements": ["ultrafine particle counts"],
      "key_findings": ["Characterized background aerosol levels that smoke detectors must distinguish from fire smoke."],
      "safety_pillars": {"prevention": 0, "detection": 2, "suppression": 0},
      "earth_applications": ["indoor air quality monitoring"],
      "verified": false
    },
    {
      "id": "FLEX",
      "name": "Flame Extinguishment Experiment",
      "family": "MDCA droplets",
      "hardware": "CIR / MDCA",
      "year": 2009,
      "fuel_phase": "liquid",
      "fuels": ["n-heptane", "methanol", "heptane/methanol mixtures"],
      "sample_geometry": "free-floating or tethered droplets, about 1-5 mm diameter",
      "objective": "Find the concentration of gaseous suppressants (CO2, He) needed to extinguish burning fuel droplets in microgravity.",
      "conditions": {"o2_pct": [14, 40], "pressure_psi": [7.3, 14.7], "flow_cm_s": [0, 0], "diluents": ["CO2", "He", "N2"]},
      "variables": ["O2 concentration", "diluent type and amount", "pressure", "droplet size", "fuel"],
      "constants": ["quiescent atmosphere", "CIR chamber"],
      "measurements": ["droplet diameter (backlit video)", "flame radiation", "OH* chemiluminescence", "extinction diameter"],
      "key_findings": [
        "Measured extinction limits of droplet flames diluted with CO2 and helium; guides suppressant concentrations in spacecraft.",
        "Discovered that large heptane droplets keep burning after visible flame extinction via low-temperature 'cool flame' chemistry.",
        "Radiative heat loss is a key extinction mechanism for large flames in microgravity."
      ],
      "safety_pillars": {"prevention": 1, "detection": 0, "suppression": 3},
      "earth_applications": ["gaseous fire suppression design", "engine and combustion chemistry models"],
      "verified": false
    },
    {
      "id": "FLEX-2",
      "name": "Flame Extinguishment Experiment - 2",
      "family": "MDCA droplets",
      "hardware": "CIR / MDCA",
      "year": 2012,
      "fuel_phase": "liquid",
      "fuels": ["n-heptane", "n-decane", "iso-octane", "hexanol", "binary fuel mixtures"],
      "sample_geometry": "single droplets and droplet pairs/arrays",
      "objective": "Study burning rate, sooting and extinction of multi-component and multi-droplet fuels, including droplets in slow convective flow.",
      "conditions": {"o2_pct": [15, 40], "pressure_psi": [7.3, 29.4], "flow_cm_s": [0, 5], "diluents": ["N2", "CO2", "He"]},
      "variables": ["fuel mixture", "O2", "pressure", "droplet spacing", "slow flow"],
      "constants": ["MDCA", "CIR"],
      "measurements": ["droplet diameter history", "soot shell imaging", "radiometry", "extinction"],
      "key_findings": [
        "Quantified how fuel mixtures and neighboring droplets change burning rate and extinction.",
        "Provides data for spray-fire and fuel-leak fire models."
      ],
      "safety_pillars": {"prevention": 1, "detection": 0, "suppression": 2},
      "earth_applications": ["spray combustion models (engines, fuel leaks)"],
      "verified": false
    },
    {
      "id": "CFI",
      "name": "Cool Flames Investigation (droplets)",
      "family": "MDCA droplets",
      "hardware": "CIR / MDCA",
      "year": 2017,
      "fuel_phase": "liquid",
      "fuels": ["n-heptane", "n-octane", "n-decane", "n-dodecane"],
      "sample_geometry": "free droplets, about 2-5 mm",
      "objective": "Study low-temperature 'cool flame' burning of fuel droplets that was first seen in FLEX.",
      "conditions": {"o2_pct": [15, 30], "pressure_psi": [14.7, 44.1], "flow_cm_s": [0, 0], "diluents": ["N2", "CO2", "He"]},
      "variables": ["fuel", "pressure", "O2", "diluent"],
      "constants": ["MDCA", "quiescent atmosphere"],
      "measurements": ["droplet diameter", "radiometry", "chemiluminescence imaging"],
      "key_findings": [
        "Cool flames can persist at temperatures far below normal flames, producing partial-oxidation products.",
        "A fire that looks extinguished may still be reacting - relevant for re-ignition and toxic products."
      ],
      "safety_pillars": {"prevention": 1, "detection": 1, "suppression": 2},
      "earth_applications": ["engine knock and low-temperature combustion models"],
      "verified": false
    },
    {
      "id": "SPICE",
      "name": "Smoke Point In Co-flow Experiment",
      "family": "MSG gas jets",
      "hardware": "MSG (SPICE flow duct)",
      "year": 2010,
      "fuel_phase": "gas",
      "fuels": ["ethylene", "ethane", "propane", "propylene", "methane"],
      "sample_geometry": "gas jet burners, sub-mm to ~1 mm nozzles, in co-flowing air",
      "objective": "Measure the smoke point (flame length at which soot escapes) of gas-jet flames in microgravity.",
      "conditions": {"o2_pct": [21, 21], "pressure_psi": [14.7, 14.7], "flow_cm_s": [0, 50], "diluents": ["N2 (fuel dilution)"]},
      "variables": ["fuel", "fuel flow rate", "co-flow speed", "nozzle size"],
      "constants": ["air co-flow", "cabin pressure"],
      "measurements": ["color video", "flame length", "smoke point"],
      "key_findings": [
        "Microgravity flames are longer and sootier than normal-gravity flames of the same fuel flow.",
        "Smoke points differ from ground values, important for smoke production and radiation in fires."
      ],
      "safety_pillars": {"prevention": 1, "detection": 2, "suppression": 0},
      "earth_applications": ["soot emission models", "fire radiation models"],
      "verified": false
    },
    {
      "id": "SLICE",
      "name": "Structure & Liftoff In Combustion Experiment",
      "family": "MSG gas jets",
      "hardware": "MSG (SPICE flow duct)",
      "year": 2012,
      "fuel_phase": "gas",
      "fuels": ["methane", "ethylene", "N2-diluted fuels"],
      "sample_geometry": "gas jet burners in co-flow",
      "objective": "Study lift-off and blow-out of jet flames, i.e. how a flame detaches and stabilizes away from the burner.",
      "conditions": {"o2_pct": [21, 21], "pressure_psi": [14.7, 14.7], "flow_cm_s": [0, 60], "diluents": ["N2"]},
      "variables": ["fuel dilution", "fuel jet speed", "co-flow speed"],
      "constants": ["air co-flow"],
      "measurements": ["video", "liftoff height", "blow-out condition"],
      "key_findings": ["Lift-off heights and stability limits differ in microgravity, testing flame stabilization theory without buoyancy."],
      "safety_pillars": {"prevention": 1, "detection": 0, "suppression": 1},
      "earth_applications": ["burner design", "gas-leak jet fire behavior"],
      "verified": false
    },
    {
      "id": "ACME-CLD",
      "name": "ACME - Coflow Laminar Diffusion Flame",
      "family": "ACME",
      "hardware": "CIR / ACME modules",
      "year": 2017,
      "fuel_phase": "gas",
      "fuels": ["methane", "ethylene", "N2-diluted fuels"],
      "sample_geometry": "round coflow burner",
      "objective": "Provide benchmark data on soot and flame structure of laminar coflow flames to validate computational combustion models.",
      "conditions": {"o2_pct": [21, 30], "pressure_psi": [7.3, 14.7], "flow_cm_s": [0, 40], "diluents": ["N2"]},
      "variables": ["fuel dilution", "fuel and coflow velocity", "pressure", "O2"],
      "constants": ["ACME burner", "CIR"],
      "measurements": ["soot volume fraction", "temperature (color ratio pyrometry)", "flame shape", "CH* imaging"],
      "key_findings": ["Benchmark flames for validating CFD soot and flame models used in fire prediction."],
      "safety_pillars": {"prevention": 1, "detection": 1, "suppression": 0},
      "earth_applications": ["validated combustion models", "cleaner burners"],
      "verified": false
    },
    {
      "id": "ACME-sFlame",
      "name": "ACME - Structure and Response of Spherical Diffusion Flames (s-Flame)",
      "family": "ACME",
      "hardware": "CIR / ACME modules",
      "year": 2017,
      "fuel_phase": "gas",
      "fuels": ["methane", "ethylene", "hydrogen", "with inert diluents"],
      "sample_geometry": "spherical porous burner",
      "objective": "Study spherical diffusion flames and their extinction to test combustion kinetics and radiation models.",
      "conditions": {"o2_pct": [21, 50], "pressure_psi": [14.7, 14.7], "flow_cm_s": [0, 0], "diluents": ["N2", "He", "CO2"]},
      "variables": ["fuel", "flow rate from burner", "O2 and diluent"],
      "constants": ["spherical burner", "quiescent chamber"],
      "measurements": ["flame radius", "temperature", "radiometry", "extinction time"],
      "key_findings": ["Radiative extinction of large spherical flames tests the limits of flame existence without buoyancy."],
      "safety_pillars": {"prevention": 1, "detection": 0, "suppression": 2},
      "earth_applications": ["combustion kinetics models"],
      "verified": false
    },
    {
      "id": "ACME-FlameDesign",
      "name": "ACME - Flame Design",
      "family": "ACME",
      "hardware": "CIR / ACME modules",
      "year": 2019,
      "fuel_phase": "gas",
      "fuels": ["ethylene", "with inert diluents"],
      "sample_geometry": "spherical porous burner (normal and inverse flames)",
      "objective": "Learn how flame structure (normal vs. inverse, O2 enrichment) controls soot formation, to design soot-free flames.",
      "conditions": {"o2_pct": [21, 80], "pressure_psi": [14.7, 14.7], "flow_cm_s": [0, 0], "diluents": ["N2"]},
      "variables": ["O2 enrichment", "normal vs inverse configuration", "stoichiometric mixture fraction"],
      "constants": ["spherical burner"],
      "measurements": ["soot luminosity", "temperature", "flame radius"],
      "key_findings": ["Oxygen-enriched and inverse flames can be made soot-free, showing how O2 level changes flame chemistry and smoke."],
      "safety_pillars": {"prevention": 2, "detection": 1, "suppression": 0},
      "earth_applications": ["low-soot combustion"],
      "verified": false
    },
    {
      "id": "ACME-BRE",
      "name": "ACME - Burning Rate Emulator",
      "family": "ACME",
      "hardware": "CIR / ACME modules",
      "year": 2018,
      "fuel_phase": "gas",
      "fuels": ["methane", "ethylene", "ethane", "with diluents"],
      "sample_geometry": "flat porous burner that emulates a burning solid/liquid surface",
      "objective": "Emulate burning of condensed materials with gaseous fuels to find flammability limits as a function of material properties (heat of combustion and gasification) in still atmospheres.",
      "conditions": {"o2_pct": [17, 40], "pressure_psi": [7.3, 14.7], "flow_cm_s": [0, 0], "diluents": ["N2"]},
      "variables": ["fuel flow (emulated burning rate)", "O2", "pressure", "fuel type"],
      "constants": ["quiescent atmosphere", "burner"],
      "measurements": ["heat flux gauges", "surface temperature", "flame shape", "extinction"],
      "key_findings": [
        "Links material properties to whether a material can sustain a flame in quiescent microgravity.",
        "Tested elevated O2 and reduced pressure relevant to exploration atmospheres."
      ],
      "safety_pillars": {"prevention": 3, "detection": 0, "suppression": 1},
      "earth_applications": ["material flammability screening"],
      "verified": false
    },
    {
      "id": "ACME-EFIELD",
      "name": "ACME - Electric-Field Effects on Laminar Diffusion Flames (E-FIELD Flames)",
      "family": "ACME",
      "hardware": "CIR / ACME modules",
      "year": 2018,
      "fuel_phase": "gas",
      "fuels": ["methane", "ethylene", "N2-diluted fuels"],
      "sample_geometry": "coflow burner with electrode mesh",
      "objective": "Use electric fields acting on flame ions ('ionic wind') to control flames - mimicking buoyancy and partial gravity.",
      "conditions": {"o2_pct": [21, 21], "pressure_psi": [14.7, 14.7], "flow_cm_s": [0, 40], "diluents": ["N2"]},
      "variables": ["electric field strength and polarity", "fuel flow", "coflow speed"],
      "constants": ["burner", "atmosphere"],
      "measurements": ["flame shape", "ion current", "soot", "temperature"],
      "key_findings": [
        "Electric fields reshape flames similar to how buoyancy does, offering a ground-free proxy for partial gravity.",
        "The only PSI combustion data set that mimics partial-gravity effects."
      ],
      "safety_pillars": {"prevention": 1, "detection": 0, "suppression": 1},
      "earth_applications": ["electric flame control", "soot reduction"],
      "verified": false
    },
    {
      "id": "ACME-CFIG",
      "name": "ACME - Cool Flames Investigation with Gases (CFI-G)",
      "family": "ACME",
      "hardware": "CIR / ACME modules",
      "year": 2021,
      "fuel_phase": "gas",
      "fuels": ["propane", "n-butane", "dimethyl ether"],
      "sample_geometry": "spherical porous burner, inside-out (O2 from burner into fuel/N2 chamber)",
      "objective": "Produce and study cool diffusion flames of gaseous fuels, including at very high oxygen concentrations.",
      "conditions": {"o2_pct": [21, 85], "pressure_psi": [14.7, 29.4], "flow_cm_s": [0, 0], "diluents": ["N2"]},
      "variables": ["O2 fraction of burner flow (up to ~85%)", "fuel", "pressure", "flow rate"],
      "constants": ["spherical burner", "inverse configuration"],
      "measurements": ["flame radius", "temperature", "chemiluminescence", "radiometry"],
      "key_findings": [
        "Highest-oxygen microgravity flames in PSI - the closest data to spacesuit and high-O2 habitat conditions.",
        "Gaseous cool flames exist and transition to/from hot flames depending on O2 and flow."
      ],
      "safety_pillars": {"prevention": 2, "detection": 1, "suppression": 1},
      "earth_applications": ["low-temperature combustion chemistry"],
      "verified": false
    }
  ]
}
```

## `data/habitats.json`

```json
{
  "_note": "Reference crew atmospheres. Values from public NASA descriptions and the challenge brief; Mars values are an assumption (same as the exploration atmosphere).",
  "habitats": [
    {"id": "earth", "name": "Earth (sea level)", "o2_pct": 20.9, "pressure_psi": 14.7, "gravity_g": 1.0, "ventilation_cm_s": 0, "notes": "Baseline. Buoyancy drives flow; ground flammability tests (e.g. NASA-STD-6001 Test 1) are done here."},
    {"id": "iss", "name": "ISS / Orion cabin", "o2_pct": 21.0, "pressure_psi": 14.7, "gravity_g": 0.0, "ventilation_cm_s": 10, "notes": "Microgravity, sea-level air. Ventilation fans are the only source of flow (~5-20 cm/s)."},
    {"id": "lunar_base", "name": "Moon Base / pressurized rover", "o2_pct": 30.0, "pressure_psi": 10.2, "gravity_g": 0.16, "ventilation_cm_s": 10, "notes": "Challenge brief: >=30% O2 at <=10.2 psi to shorten spacesuit pre-breathe. ~40% more O2 than Earth air."},
    {"id": "exploration", "name": "Exploration atmosphere (8.2 psi / 34%)", "o2_pct": 34.0, "pressure_psi": 8.2, "gravity_g": 0.16, "ventilation_cm_s": 10, "notes": "NASA Exploration Atmospheres Working Group recommendation for frequent-EVA vehicles."},
    {"id": "mars", "name": "Mars habitat (assumed)", "o2_pct": 34.0, "pressure_psi": 8.2, "gravity_g": 0.38, "ventilation_cm_s": 10, "notes": "Assumed to match the exploration atmosphere; partial gravity 0.38 g."},
    {"id": "spacesuit", "name": "Spacesuit", "o2_pct": 100.0, "pressure_psi": 4.3, "gravity_g": 0.16, "ventilation_cm_s": 0, "notes": "100% O2 at 4.3 psi. Highest O2 fraction humans breathe in exploration."}
  ]
}
```

## NASA PSI CSVs in `data/resources/` (summarised: header + first rows)

### `data/resources/PSI-23_Experimental table_ACME s-Flame.csv` (19 lines incl. header, 2.4 KB)

```text
Test Type,Test Day*,Year,Month,Date,Atmosphere*,Fuel Bottle,Flames Ignited*,Notes
First round of tests with nitrogen-diluted fuel and oxygen,19254,2019,Sept.,11,~21% O2 with N2,50% C2H4 with N2,13,*Test Day is formatted YYDDD where YY identfies year and DDD identifies day of year (GMT). 
First round of tests with nitrogen-diluted fuel and oxygen,19256,2019,Sept.,13,~21% O2 with N3,50% C2H4 with N3,16,*Atmosphere is ~1 atm but pressure increases and O2% drops with vitiation.
First round of tests with nitrogen-diluted fuel and oxygen,19304,2019,Oct.,31,~21% O2 with N4,45% CH4 with N2,9,*Flames Ignited is the number ignited on that day (neglecting the day change on ISS).
...
```

### `data/resources/PSI-26_Experimental table_BASS.csv` (123 lines incl. header, 4.6 KB)

```text
Date,GMT,As Run Test #,Test #,Sample #,Fuel Sample Material
3/30/2012,90,1,1,4,SIBAL 2 cm
3/30/2012,90,2,42,24,PMMA sphere 2 cm
3/30/2012,90,3,18,19,PMMA sphere 1 cm
...
```

### `data/resources/PSI-69_Experimental table_FLEX.csv` (275 lines incl. header, 24.2 KB)

```text
FLEX Test #,FLEX Identifier,Test Date,Test GMT,Fuel,Ambient pressure; mmHg,O initial ambient composition; mole fraction,N initial ambient composition; mole fraction,CO initial ambient composition; mole fraction,He initial ambient composition; mole fraction,Droplet initial diameter; mm,Visible flame extinction diameter; mm,Burning rate; mm,Burn time; s,Test end
1,20CAL08,3/5/2009,17:22:03,Methanol,757.7,0.21,0.79,0,0,1.69,0.89,0.52,4.3,Disruption
2,20CAL10,3/5/2009,19:20:06,Methanol,762,0.21,0.79,0,0,1.86,0.94,0.6,5,Extinction
3,20CAL12,3/5/2009,21:17:46,Methanol,764.2,0.21,0.79,0,0,1.61,0.92,0.58,3.2,Extinction
...
```

### `data/resources/PSI-98_Experimental table_SAFFIRE-1.csv` (5 lines incl. header, 0.5 KB)

```text
Sample Number ,Material,Sample Thickness (cm),Sample Length (cm),Sample Width (cm),Air Flow (cm/s),Percent O2,Ignition Power (W),Ignition Time (s),Burn Time (s),Flow Direction ,Camera 1,Camera 2
S1,SIBAL Fabric,0.37,40.6,94,20,21.5 - 21.7,182,8,420,Concurrent,S1C1,S1C2
S2,SIBAL Fabric,0.37,40.6,94,20,~ 21.5,182,8,70,Opposed,S2C1,S2C2
F1C1/F1C2,Pre-test flow visulation data for sample 1,,,,,,,,,,,
...
```

## `requirements.txt`

```text
streamlit==1.66.1
pandas>=2.2
plotly>=5.24
scikit-learn>=1.5
google-genai>=1.0
pytest>=8.0
```

## `.github/workflows/tests.yml`

```yaml
name: tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
          cache: pip
      - run: pip install -r requirements.txt
      - run: python -m pytest -q
      - run: python -m flame.evaluate
```

## `.gitignore`

```text
.venv/
__pycache__/
*.pyc
.pytest_cache/
.env
.streamlit/secrets.toml
.claude/
notes/
```

---

Snapshot written on 2026-12-06. If the code changes, update Part 2.
