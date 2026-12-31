# Project 1: Music Track Intelligence ETL + EDA Pipeline

---

## 📌 Project Description & Milestone Submission (Makeup)

> **Submission Note:** This section contains the project description and milestone declaration covering the required problem statement, dataset selection, loading destination, and EDA plan.

### 1. The Problem
The digital music industry generates massive catalogs of streaming and purchase data across contrasting genres. However, raw API responses are often unstructured, prone to missing attributes (such as unlisted collection titles or irregular pricing tiers), and contain redundant cross-genre entries. Without an automated, validated ETL pipeline, performing reliable analytics on track durations, commercial pricing structures, and historical catalog trends is error-prone.

### 2. The Data (Data Source Selected & Finalized)
* **API Source:** Apple iTunes Search API (`https://itunes.apple.com/search`)
* **Entities:** Musical tracks (`entity=song`) harvested across 12 distinct genres (*Rock, Pop, Hip-Hop, Jazz, Electronic, Classical, Country, R&B, Metal, Reggae, Blues, and Indie*).
* **Finalized Scope:** 595 raw extracted records $\rightarrow$ **584 validated, deduplicated track entries** spanning release years from 1956 to 2026.
* **Key Fields:** Unique Track ID, Track Title, Artist Name, Album Name, Genre, Duration (ms/min), Price, Currency, Release Date, Explicitness Rating, and Streamability.

### 3. What We Built (Pipeline Architecture)
* **Extract:** Python `requests` module querying live endpoints across genres with retry and timeout protections.
* **Validate (Pydantic V2):** Strict schema models (`RawTrackModel`) enforcing type integrity, coercing numeric values, and applying custom validators to handle missing album names and null prices safely.
* **Transform (pandas):** Deduplication by primary key `track_id`, duration conversion ($ms \rightarrow min$), datetime decomposition (extracting `release_year` and `release_decade`), and explicitness binarization.

### 4. Loading Destination Finalized
* **Primary Destination:** Indexed relational database (**SQLite** - `data/music_tracks.db`) with dedicated B-tree indexes on `genre`, `artist_name`, and `release_year` for sub-millisecond query performance.
* **Secondary Destination:** Portable flat CSV (`data/music_tracks.csv`) and raw JSON audit cache (`data/raw_extracted.json`).

### 5. Exploratory Data Analysis (EDA) Aim & Objectives
* **Genre Runtime Distribution:** Compare track duration distributions across genres to test whether Classical/Metal significantly outlasts commercial Pop.
* **Historical Release Trends:** Analyze catalog growth and the secular trend toward shorter song runtimes from the 1960s to 2020s.
* **Commercial Monetization:** Assess price point rigidity (\$1.29 vs. \$0.69) and verify whether song duration influences digital purchase price.
* **Correlation Modeling:** Evaluate relationships between duration, release era, explicitness, and market price using correlation matrices and heatmaps.

---

## Executive Overview
This project delivers an end-to-end Data Engineering and Exploratory Data Analysis (EDA) pipeline built in Python. The system extracts live music catalog data from the **Apple iTunes Search API**, enforces schema validity and data hygiene using **Pydantic V2**, transforms and engineers analytical features with **pandas**, persists the clean dataset into an indexed **SQLite relational database** (and companion CSV export), and conducts a structured **Exploratory Data Analysis** complete with publication-grade visualizations.

---

## 1. Choice of Dataset & API Justification

### Data Source
* **API:** Apple iTunes Search API (`https://itunes.apple.com/search`)
* **Endpoint Type:** Public RESTful JSON API
* **Entities Ingested:** Musical tracks (`entity=song`) harvested across 12 distinct genres: *Rock, Pop, Hip-Hop, Jazz, Electronic, Classical, Country, R&B, Metal, Reggae, Blues, and Indie*.
* **Catalog Yield:** 595 raw extracted records, yielding **584 validated, deduplicated tracks** spanning releases from 1956 to 2026.

### Why This Dataset Was Chosen
1. **Multidimensional Feature Richness:**
   Unlike simple toy datasets that only contain numeric values or strings, the iTunes catalog provides an optimal combination of:
   * **Continuous variables:** Track duration in milliseconds (`trackTimeMillis`), purchase price (`trackPrice`).
   * **Categorical variables:** Primary genre, content explicitness rating (`trackExplicitness`), storefront territory, currency.
   * **Temporal variables:** Precise ISO 8601 release timestamps (`releaseDate`).
   * **Relational keys:** Distinct track ID (`trackId`), artist ID (`artistId`), and collection/album ID (`collectionId`).
2. **Real-World Data Hygiene Challenges:**
   The raw API responses contain real-world irregularities that necessitate a robust ETL process:
   * Missing album names on standalone singles.
   * Null or non-standard price fields on promo tracks.
   * Overlapping genre query responses requiring deduplication.
3. **Accessibility, Reproducibility & Zero Key Constraints:**
   The iTunes Search API requires no private API keys, OAuth tokens, or payment gateways. This guarantees 100% reproducibility for course evaluators without setup friction or credential management.

---

## 2. Storage Strategy & Destination Justification

The pipeline loads the transformed dataset into two complementary storage tiers:

### Primary Destination: SQLite Relational Database (`data/music_tracks.db`)
* **Target Table:** `tracks`
* **Schema Definition:**
  ```sql
  CREATE TABLE tracks (
      track_id INTEGER PRIMARY KEY,
      track_name TEXT NOT NULL,
      artist_name TEXT NOT NULL,
      album_name TEXT,
      genre TEXT,
      duration_min REAL,
      duration_ms INTEGER,
      price REAL,
      currency TEXT,
      country TEXT,
      release_year INTEGER,
      release_decade INTEGER,
      release_date TEXT,
      is_explicit INTEGER,
      is_streamable INTEGER
  );
  ```
* **Performance Optimization (Indexation):**
  To support sub-millisecond query latency during analytical aggregations and dashboarding, three B-tree indexes were constructed:
  * `idx_tracks_genre` on `genre`
  * `idx_tracks_artist` on `artist_name`
  * `idx_tracks_year` on `release_year`

#### Why SQLite?
1. **ACID Compliance & Data Integrity:** Relational schema guarantees strict typing, primary key uniqueness on `track_id`, and atomic writes.
2. **Serverless & Self-Contained:** SQLite requires zero server daemon setup (unlike PostgreSQL or MySQL), packaging the entire analytical database into a single portable binary file (`music_tracks.db`).
3. **Direct Integration with Analytical Tools:** Python's native `sqlite3` library and pandas `pd.read_sql_query` enable analysts to run expressive SQL aggregations directly into memory.

### Secondary Destination: Portable CSV Export (`data/music_tracks.csv`)
* Serves as a flat, universal data exchange format for non-technical stakeholders, Excel audits, and external visualization tools.

---

## 3. Data Transformation & Pydantic Validation Strategy

The **T (Transform)** phase is divided into two strict stages:

### Stage A: Pydantic V2 Schema Validation (`models.py`)
Incoming JSON records pass through `RawTrackModel(BaseModel)` before touching pandas:
* **Type Enforcement:** Coerces and validates integer IDs, string titles, and numeric prices.
* **Custom Field Validators:**
  * `@field_validator("trackPrice")`: Intercepts null, missing, or negative values and assigns the default iTunes standard tier (`$0.99`).
  * `@field_validator("collectionName")`: Replaces empty strings or nulls with `"Single / Unknown Album"`.
  * `@field_validator("primaryGenreName")`: Catches untagged records and categorizes them as `"Unclassified"`.
* **Integrity Audit:** Records failing schema validation are caught in `except ValidationError` blocks, logged with exact field error traces, and excluded from the downstream load.

### Stage B: Pandas Feature Engineering & Hygiene (`pipeline.py`)
1. **Deduplication:** Dropped duplicate tracks caused by multi-genre queries (`drop_duplicates(subset=['track_id'])`), removing 11 redundant records.
2. **Duration Normalization:** Engineered `duration_min` by calculating `duration_ms / 60000.0`, rounded to 2 decimal places.
3. **Temporal Decomposition:** Parsed UTC timestamps into datetime objects, extracting `release_year` and grouping into decade bins (`release_decade`).
4. **Explicitness Binarization:** Normalized categorical rating strings (`notExplicit`, `explicit`) into boolean flags (`is_explicit`).
5. **Outlier Boundary Filter:** Filtered anomalies (such as ringtones $< 30$ seconds or audiobooks $> 30$ minutes).

---

## 4. Exploratory Data Analysis (EDA) Scope & Findings

The EDA was conducted by querying the SQLite database directly and answering specific questions about musical composition, commercial pricing, and historical catalog trends.

### Descriptive Statistics Summary
| Metric | Mean | Std Dev | Min | 25% | Median | 75% | Max |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Duration (Minutes)** | **3.70** | 1.09 | 0.98 | 3.09 | **3.57** | 4.18 | 9.13 |
| **Track Price ($)** | **1.25** | 0.11 | 0.69 | 1.29 | **1.29** | 1.29 | 1.29 |
| **Release Year** | **2009.9** | 15.7 | 1956 | 2004 | **2015** | 2021 | 2026 |

---

### Key Research Questions & Visual Findings

#### Finding 1: Genre Composition and Catalog Density
* **Chart:** `charts/01_genre_distribution.png`
* **Insight:** Pop (81 tracks), R&B/Soul (77 tracks), Alternative (74 tracks), and Country (55 tracks) form the largest shares of the catalog. The sample provides balanced representation across both mainstream and niche musical traditions.

#### Finding 2: Song Duration Dynamics by Genre
* **Chart:** `charts/02_duration_by_genre.png`
* **Insight:** 
  * **Metal** tracks exhibit the longest average duration (**5.56 minutes**, median 5.53 min), followed by **Jazz** (**4.67 minutes**) and **Rock** (**4.35 minutes**).
  * In contrast, commercial **Pop** and **Alternative** cluster tightly around **3.3 to 3.6 minutes**, reflecting radio and modern streaming optimization where shorter songs maximize play counts and algorithmic rotation.

#### Finding 3: Historical Decade Evolution (1960s – 2020s)
* **Chart:** `charts/03_release_year_trends.png`
* **Insight:** Dual-axis analysis reveals a surge in digital catalog availability from the 2000s onward. Average song duration peaked during the album-oriented classic rock era (1970s–1980s, averaging ~4.2–4.5 minutes) and steadily tapered toward 3.5 minutes in recent decades.

#### Finding 4: Pricing Rigidity & Advisory Distribution
* **Chart:** `charts/04_pricing_and_explicitness.png`
* **Insight:** The Apple ecosystem enforces standardized digital price points: 92% of tracks are priced at the premium **$1.29 tier**, with legacy or promotional songs set at **$0.69**. 

#### Finding 5: Attribute Correlation Matrix
* **Chart:** `charts/05_correlation_matrix.png`
* **Insight:** Correlation analysis shows near-zero correlation between track duration and price ($r = -0.04$), confirming that digital music is monetized per track rather than by length. Release year displays a mild negative correlation with duration ($r = -0.15$), confirming the secular trend toward shorter song lengths over time.

---

## 5. Project Directory Structure
```
etl_music_pipeline/
├── data/
│   ├── raw_extracted.json       <- Raw extraction audit cache
│   ├── music_tracks.db          <- Indexed SQLite production database
│   └── music_tracks.csv         <- Clean exported CSV dataset
├── charts/
│   ├── 01_genre_distribution.png
│   ├── 02_duration_by_genre.png
│   ├── 03_release_year_trends.png
│   ├── 04_pricing_and_explicitness.png
│   └── 05_correlation_matrix.png
├── models.py                    <- Pydantic V2 validation schema
├── pipeline.py                  <- End-to-end automated ETL script
├── eda_analysis.py              <- Standalone automated EDA execution script
├── eda_notebook.ipynb           <- Interactive Jupyter notebook
├── requirements.txt             <- Project dependencies
└── PROJECT_REPORT.md            <- Complete project documentation
```

---

## 6. How to Run

### Step 1: Run the ETL Pipeline
Extracts live data from the API, runs Pydantic validation, transforms the data in pandas, and writes to SQLite:
```bash
python pipeline.py
```

### Step 2: Run the EDA Script
Queries the SQLite database, computes statistical summaries, and exports all 5 charts to `charts/`:
```bash
python eda_analysis.py
```

### Step 3: Open the Interactive Jupyter Notebook
```bash
code eda_notebook.ipynb
```
Setup on my laptop: Python 3.14, pipeline ran, 565 clean tracks
