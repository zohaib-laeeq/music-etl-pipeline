"""
pipeline.py
Production-grade ETL pipeline extracting music track data from the iTunes Search API,
validating schemas with Pydantic, transforming and engineering features with pandas,
and persisting into both a relational SQLite database and a portable CSV file.
"""

import json
import logging
import sqlite3
from pathlib import Path
from typing import List, Dict, Any

import pandas as pd
import requests
from pydantic import ValidationError

from models import RawTrackModel

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("ETL_Pipeline")

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "music_tracks.db"
CSV_PATH = DATA_DIR / "music_tracks.csv"
RAW_CACHE_PATH = DATA_DIR / "raw_extracted.json"

# Curated genres to build a diverse cross-sectional music intelligence dataset
GENRES_TO_HARVEST = [
    "Rock",
    "Pop",
    "Hip-Hop",
    "Jazz",
    "Electronic",
    "Classical",
    "Country",
    "R&B",
    "Metal",
    "Reggae",
    "Blues",
    "Indie",
]

API_ENDPOINT = "https://itunes.apple.com/search"


# ==========================================
# 1. EXTRACT
# ==========================================
def extract_tracks(genres: List[str], limit_per_genre: int = 50) -> List[Dict[str, Any]]:
    """
    Extract track records from the iTunes Search API for specified genres.
    """
    logger.info("=== STEP 1: EXTRACTING DATA FROM ITUNES API ===")
    all_raw_tracks: List[Dict[str, Any]] = []

    for genre in genres:
        params = {
            "term": genre,
            "entity": "song",
            "limit": limit_per_genre,
        }
        try:
            logger.info(f"Fetching {limit_per_genre} tracks for genre: '{genre}'...")
            response = requests.get(API_ENDPOINT, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            results = data.get("results", [])
            logger.info(f"  -> Successfully retrieved {len(results)} records for '{genre}'.")
            all_raw_tracks.extend(results)
        except requests.RequestException as e:
            logger.error(f"  -> Network/HTTP error fetching genre '{genre}': {e}")

    logger.info(f"Total raw records extracted: {len(all_raw_tracks)}")

    # Cache raw JSON to disk for transparency and auditability
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(RAW_CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(all_raw_tracks, f, indent=2)
    logger.info(f"Raw cache saved to: {RAW_CACHE_PATH}")

    return all_raw_tracks


# ==========================================
# 2. TRANSFORM & VALIDATE
# ==========================================
def validate_and_transform(raw_records: List[Dict[str, Any]]) -> pd.DataFrame:
    """
    Validates each record using Pydantic, applies business transformations,
    cleans missing values, and engineers new features using pandas.
    """
    logger.info("=== STEP 2: VALIDATING & TRANSFORMING DATA ===")
    validated_records: List[Dict[str, Any]] = []
    dropped_count = 0

    # Phase 2A: Pydantic Validation
    for record in raw_records:
        try:
            validated_obj = RawTrackModel(**record)
            validated_records.append(validated_obj.model_dump())
        except ValidationError as val_err:
            dropped_count += 1
            logger.debug(f"Record validation failed: {val_err.errors()[0]}")

    logger.info(f"Pydantic Validation Complete:")
    logger.info(f"  - Valid records kept: {len(validated_records)}")
    logger.info(f"  - Malformed records rejected: {dropped_count}")

    if not validated_records:
        raise ValueError("No records passed Pydantic validation! Aborting pipeline.")

    # Phase 2B: Pandas Transformation & Feature Engineering
    df = pd.DataFrame(validated_records)

    # 1. Rename columns to clear, relational snake_case format
    column_mapping = {
        "trackId": "track_id",
        "trackName": "track_name",
        "artistName": "artist_name",
        "collectionName": "album_name",
        "primaryGenreName": "genre",
        "trackPrice": "price",
        "currency": "currency",
        "country": "country",
        "trackTimeMillis": "duration_ms",
        "releaseDate": "release_date_raw",
        "trackExplicitness": "explicitness_raw",
        "isStreamable": "is_streamable",
    }
    df = df.rename(columns=column_mapping)

    # 2. Deduplication by primary key
    initial_len = len(df)
    df = df.drop_duplicates(subset=["track_id"]).reset_index(drop=True)
    logger.info(f"Deduplication: removed {initial_len - len(df)} duplicate tracks.")

    # 3. Feature Engineering: Duration in minutes
    df["duration_min"] = (df["duration_ms"] / 60000.0).round(2)

    # 4. Feature Engineering: Datetime parsing & temporal features
    df["release_date"] = pd.to_datetime(df["release_date_raw"], errors="coerce", utc=True)
    df["release_year"] = df["release_date"].dt.year.fillna(2000).astype(int)
    df["release_decade"] = (df["release_year"] // 10) * 10

    # 5. Feature Engineering: Boolean explicitness flag
    df["is_explicit"] = df["explicitness_raw"].str.lower() == "explicit"

    # 6. Cleaning: Remove unrealistic tracks (e.g., duration < 30 sec or > 30 min)
    valid_duration_mask = (df["duration_min"] >= 0.5) & (df["duration_min"] <= 30.0)
    df = df[valid_duration_mask].reset_index(drop=True)

    # 7. Select and order final presentation columns
    final_columns = [
        "track_id",
        "track_name",
        "artist_name",
        "album_name",
        "genre",
        "duration_min",
        "duration_ms",
        "price",
        "currency",
        "country",
        "release_year",
        "release_decade",
        "release_date",
        "is_explicit",
        "is_streamable",
    ]
    df = df[final_columns]

    logger.info(f"Transformation complete. Final clean dataset shape: {df.shape}")
    return df


# ==========================================
# 3. LOAD
# ==========================================
def load_data(df: pd.DataFrame, db_path: Path = DB_PATH, csv_path: Path = CSV_PATH) -> None:
    """
    Persists transformed data into SQLite database and exports a clean CSV.
    Creates indexing for optimized analytical queries.
    """
    logger.info("=== STEP 3: LOADING DATA TO DESTINATIONS ===")

    # Destination A: SQLite Database
    conn = sqlite3.connect(db_path)
    try:
        # Prepare datetime for SQLite storage
        df_sql = df.copy()
        df_sql["release_date"] = df_sql["release_date"].dt.strftime("%Y-%m-%d %H:%M:%S")

        df_sql.to_sql(name="tracks", con=conn, if_exists="replace", index=False)

        # Create indexes for fast analytical query performance
        cursor = conn.cursor()
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_tracks_genre ON tracks(genre);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_tracks_artist ON tracks(artist_name);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_tracks_year ON tracks(release_year);")
        conn.commit()

        # Verify load
        count = cursor.execute("SELECT COUNT(*) FROM tracks;").fetchone()[0]
        logger.info(f"SQLite Load Success: {count} rows stored in '{db_path.name}' (table: tracks).")
    finally:
        conn.close()

    # Destination B: Portable CSV export
    df.to_csv(csv_path, index=False, encoding="utf-8")
    logger.info(f"CSV Export Success: saved to '{csv_path.name}'.")


# ==========================================
# MAIN EXECUTION ROUTINE
# ==========================================
def run_pipeline():
    """Executes the full Extract, Transform, Load pipeline."""
    logger.info("Starting Music Track Intelligence ETL Pipeline...")
    raw_data = extract_tracks(genres=GENRES_TO_HARVEST, limit_per_genre=50)
    clean_df = validate_and_transform(raw_data)
    load_data(clean_df)
    logger.info("Pipeline executed successfully and all artifacts loaded!")
    return clean_df


if __name__ == "__main__":
    run_pipeline()
