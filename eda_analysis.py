"""
eda_analysis.py
Structured Exploratory Data Analysis (EDA) on the loaded music track dataset.
Connects directly to the SQLite database, performs statistical inspections,
computes hypothesis-driven metrics, and generates publication-grade visualizations.
"""

import sqlite3
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CHARTS_DIR = BASE_DIR / "charts"
DB_PATH = DATA_DIR / "music_tracks.db"

# Configure visual style
sns.set_theme(style="whitegrid", font_scale=1.1)
plt.rcParams["figure.dpi"] = 300
plt.rcParams["savefig.bbox"] = "tight"


def run_eda():
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    print("=" * 70)
    print("       MUSIC TRACK INTELLIGENCE: EXPLORATORY DATA ANALYSIS (EDA)")
    print("=" * 70)

    # 1. Connect to SQLite database
    print(f"\n[1] Connecting to SQLite Database at: {DB_PATH.name}")
    conn = sqlite3.connect(DB_PATH)
    query = """
        SELECT 
            track_id, track_name, artist_name, album_name, genre,
            duration_min, duration_ms, price, currency, country,
            release_year, release_decade, release_date,
            is_explicit, is_streamable
        FROM tracks;
    """
    df = pd.read_sql_query(query, conn)
    conn.close()

    print(f"Data retrieved successfully. Total rows: {df.shape[0]}, Columns: {df.shape[1]}")

    # 2. Structural Integrity & Missing Values
    print("\n" + "=" * 50)
    print("[2] DATASET STRUCTURE & INTEGRITY CHECK")
    print("=" * 50)
    print(df.info())
    print("\nMissing values per column:")
    print(df.isnull().sum())

    # 3. Descriptive Statistics
    print("\n" + "=" * 50)
    print("[3] NUMERICAL SUMMARY STATISTICS")
    print("=" * 50)
    print(df[["duration_min", "price", "release_year"]].describe().round(2))

    # 4. Statistical Distributions & Hypothesis Tests
    print("\n" + "=" * 50)
    print("[4] CATEGORICAL & COMPARATIVE METRICS")
    print("=" * 50)
    print("\nTop 10 Genres by Track Volume:")
    print(df["genre"].value_counts().head(10))

    print("\nDuration (Minutes) by Genre (Mean & Median):")
    duration_stats = (
        df.groupby("genre")["duration_min"]
        .agg(["count", "mean", "median", "std"])
        .sort_values(by="mean", ascending=False)
        .round(2)
    )
    print(duration_stats.head(10))

    print("\nExplicitness Distribution:")
    explicit_summary = df["is_explicit"].value_counts(normalize=True) * 100
    print(f"Explicit tracks: {explicit_summary.get(1, 0.0):.2f}%")
    print(f"Clean tracks:    {explicit_summary.get(0, 0.0):.2f}%")

    # =========================================================
    # VISUALIZATIONS
    # =========================================================
    print("\n" + "=" * 50)
    print("[5] GENERATING CHARTS FOR DOCUMENTATION")
    print("=" * 50)

    # Chart 1: Genre Distribution
    fig, ax = plt.subplots(figsize=(10, 6))
    top_genres = df["genre"].value_counts().head(12)
    palette = sns.color_palette("mako", len(top_genres))
    bars = ax.barh(top_genres.index[::-1], top_genres.values[::-1], color=palette, edgecolor="black", linewidth=0.6)
    ax.set_title("Track Count Distribution Across Major Genres", fontsize=14, fontweight="bold", pad=15)
    ax.set_xlabel("Number of Tracks Harvested", fontsize=12)
    ax.set_ylabel("Genre", fontsize=12)
    # Add data labels
    for bar in bars:
        ax.text(
            bar.get_width() + 1,
            bar.get_y() + bar.get_height() / 2,
            f"{int(bar.get_width())}",
            va="center",
            fontsize=10,
            fontweight="semibold",
        )
    chart1_path = CHARTS_DIR / "01_genre_distribution.png"
    plt.savefig(chart1_path)
    plt.close()
    print(f" -> Generated: {chart1_path.name}")

    # Chart 2: Track Duration Distribution by Genre (Box Plot)
    fig, ax = plt.subplots(figsize=(12, 7))
    top_10_genre_names = df["genre"].value_counts().head(10).index
    df_top_genres = df[df["genre"].isin(top_10_genre_names)]
    sns.boxplot(
        data=df_top_genres,
        x="genre",
        y="duration_min",
        hue="genre",
        palette="Spectral",
        order=top_10_genre_names,
        legend=False,
        ax=ax,
        fliersize=3,
        linewidth=1.2,
    )
    ax.set_title("Song Duration Distribution Across Top 10 Genres", fontsize=14, fontweight="bold", pad=15)
    ax.set_xlabel("Genre", fontsize=12)
    ax.set_ylabel("Duration (Minutes)", fontsize=12)
    ax.tick_params(axis="x", rotation=30)
    chart2_path = CHARTS_DIR / "02_duration_by_genre.png"
    plt.savefig(chart2_path)
    plt.close()
    print(f" -> Generated: {chart2_path.name}")

    # Chart 3: Temporal Trends (Average Duration & Release Count by Decade)
    fig, ax1 = plt.subplots(figsize=(11, 6))
    decade_data = (
        df[df["release_year"] >= 1960]
        .groupby("release_decade")
        .agg(
            track_count=("track_id", "count"),
            avg_duration=("duration_min", "mean"),
        )
        .reset_index()
    )

    color_bars = "#34495e"
    color_line = "#e74c3c"

    ax1.bar(
        decade_data["release_decade"].astype(str) + "s",
        decade_data["track_count"],
        color=color_bars,
        alpha=0.85,
        edgecolor="black",
        width=0.5,
        label="Track Volume",
    )
    ax1.set_xlabel("Release Decade", fontsize=12, fontweight="semibold")
    ax1.set_ylabel("Catalog Count", fontsize=12, color=color_bars, fontweight="semibold")
    ax1.tick_params(axis="y", labelcolor=color_bars)

    ax2 = ax1.twinx()
    ax2.plot(
        decade_data["release_decade"].astype(str) + "s",
        decade_data["avg_duration"],
        color=color_line,
        marker="o",
        linewidth=2.5,
        markersize=8,
        label="Avg Duration (min)",
    )
    ax2.set_ylabel("Average Duration (Minutes)", fontsize=12, color=color_line, fontweight="semibold")
    ax2.tick_params(axis="y", labelcolor=color_line)
    ax2.grid(False)

    plt.title("Catalog Composition & Average Track Duration Across Decades", fontsize=14, fontweight="bold", pad=15)
    chart3_path = CHARTS_DIR / "03_release_year_trends.png"
    plt.savefig(chart3_path)
    plt.close()
    print(f" -> Generated: {chart3_path.name}")

    # Chart 4: Explicit Content Prevalence by Genre
    fig, ax = plt.subplots(figsize=(11, 6))
    explicit_by_genre = (
        df_top_genres.groupby("genre")["is_explicit"]
        .mean()
        .mul(100)
        .sort_values(ascending=False)
        .reset_index()
    )
    sns.barplot(
        data=explicit_by_genre,
        x="genre",
        y="is_explicit",
        hue="genre",
        palette="Reds_r",
        legend=False,
        edgecolor="black",
        linewidth=0.8,
        ax=ax,
    )
    ax.set_title("Prevalence of Explicit Content by Music Genre (%)", fontsize=14, fontweight="bold", pad=15)
    ax.set_xlabel("Genre", fontsize=12)
    ax.set_ylabel("Explicit Percentage (%)", fontsize=12)
    ax.set_ylim(0, max(explicit_by_genre["is_explicit"].max() + 10, 40))
    ax.tick_params(axis="x", rotation=30)
    for p in ax.patches:
        ax.annotate(
            f"{p.get_height():.1f}%",
            (p.get_x() + p.get_width() / 2.0, p.get_height() + 1.0),
            ha="center",
            va="bottom",
            fontsize=10,
            fontweight="semibold",
        )
    chart4_path = CHARTS_DIR / "04_pricing_and_explicitness.png"
    plt.savefig(chart4_path)
    plt.close()
    print(f" -> Generated: {chart4_path.name}")

    # Chart 5: Correlation Heatmap
    fig, ax = plt.subplots(figsize=(8, 6))
    corr_cols = ["duration_min", "price", "release_year", "is_explicit", "is_streamable"]
    corr_matrix = df[corr_cols].corr()
    sns.heatmap(
        corr_matrix,
        annot=True,
        fmt=".2f",
        cmap="coolwarm",
        vmin=-0.5,
        vmax=0.5,
        linewidths=1.0,
        square=True,
        ax=ax,
        cbar_kws={"shrink": 0.8},
    )
    ax.set_title("Correlation Heatmap of Audio & Market Attributes", fontsize=13, fontweight="bold", pad=15)
    chart5_path = CHARTS_DIR / "05_correlation_matrix.png"
    plt.savefig(chart5_path)
    plt.close()
    print(f" -> Generated: {chart5_path.name}")

    print("\n" + "=" * 50)
    print("EDA ANALYSIS AND CHART GENERATION COMPLETE!")
    print(f"All 5 charts successfully saved to: {CHARTS_DIR}")
    print("=" * 50)


if __name__ == "__main__":
    run_eda()
