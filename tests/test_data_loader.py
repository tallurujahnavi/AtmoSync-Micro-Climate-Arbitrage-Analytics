
"""
Unit Tests for AtmoSync Data Loader
Module: tests/test_data_loader.py

Tests dataset loading, climate validation,
dataset inspection, and data dictionary generation.
"""

import sys
from pathlib import Path

import pandas as pd
import pytest

# Add src folder to Python path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from data_loader import (
    load_dataset,
    generate_validation_summary,
    inspect_dataset_structure,
    generate_data_dictionary,
)


# --------------------------------------------------
# SAMPLE DATASET
# --------------------------------------------------

def create_sample_dataset():
    """Create a valid sample climate dataset."""

    return pd.DataFrame({
        "country": ["India", "India"],
        "location_name": ["Nellore", "Vijayawada"],
        "latitude": [14.44, 16.51],
        "longitude": [79.98, 80.64],
        "temperature_celsius": [25.0, 28.0],
        "humidity": [75, 65],
        "precip_mm": [5.0, 10.0],
        "uv_index": [6.0, 7.0],
        "last_updated": [
            "2026-12-01",
            "2026-12-02"
        ],
    })


# --------------------------------------------------
# DATA LOADING TESTS
# --------------------------------------------------

def test_load_valid_dataset(tmp_path):
    """Test loading a valid climate CSV file."""

    df = create_sample_dataset()

    csv_path = tmp_path / "climate_data.csv"
    df.to_csv(csv_path, index=False)

    loaded_df, is_synthetic = load_dataset(str(csv_path))

    assert isinstance(loaded_df, pd.DataFrame)
    assert len(loaded_df) == 2
    assert "temperature_celsius" in loaded_df.columns
    assert is_synthetic is False


def test_load_dataset_missing_required_column(tmp_path):
    """Test missing required column validation."""

    df = create_sample_dataset()
    df = df.drop(columns=["humidity"])

    csv_path = tmp_path / "invalid_data.csv"
    df.to_csv(csv_path, index=False)

    with pytest.raises(
        ValueError,
        match="Required climate columns"
    ):
        load_dataset(str(csv_path))


def test_load_nonexistent_dataset():
    """Test loading a file that does not exist."""

    with pytest.raises(FileNotFoundError):
        load_dataset("missing_climate_data.csv")


# --------------------------------------------------
# CLIMATE DATA VALIDATION TESTS
# --------------------------------------------------

def test_validation_summary_passed():
    """Test validation summary for clean climate data."""

    df = create_sample_dataset()
    summary = generate_validation_summary(df)

    assert summary["total_rows"] == 2
    assert summary["total_columns"] == 9
    assert summary["overall_status"] == "PASSED"
    assert summary["total_missing_values"] == 0
    assert summary["duplicate_rows"] == 0


def test_validation_detects_invalid_humidity():
    """Test detection of humidity outside valid range."""

    df = create_sample_dataset()
    df.loc[0, "humidity"] = 150

    summary = generate_validation_summary(df)

    assert summary["invalid_values"]["humidity"] == 1
    assert summary["overall_status"] == "REVIEW REQUIRED"


def test_validation_detects_invalid_temperature():
    """Test detection of invalid temperature values."""

    df = create_sample_dataset()
    df.loc[0, "temperature_celsius"] = 100

    summary = generate_validation_summary(df)

    assert summary["invalid_values"]["temperature_celsius"] == 1
    assert summary["overall_status"] == "REVIEW REQUIRED"


def test_validation_detects_missing_values():
    """Test missing value detection."""

    df = create_sample_dataset()
    df.loc[0, "humidity"] = None

    summary = generate_validation_summary(df)

    assert summary["total_missing_values"] == 1
    assert summary["overall_status"] == "REVIEW REQUIRED"


def test_validation_detects_duplicate_rows():
    """Test duplicate record detection."""

    df = create_sample_dataset()

    df = pd.concat(
        [df, df.iloc[[0]]],
        ignore_index=True
    )

    summary = generate_validation_summary(df)

    assert summary["duplicate_rows"] == 1
    assert summary["overall_status"] == "REVIEW REQUIRED"


# --------------------------------------------------
# INFINITE VALUE VALIDATION TESTS
# --------------------------------------------------

def test_validation_detects_positive_infinity():
    """Test detection of positive infinity in precipitation."""

    df = create_sample_dataset()
    df.loc[0, "precip_mm"] = float("inf")

    summary = generate_validation_summary(df)

    assert summary["invalid_values"]["precip_mm"] == 1
    assert summary["overall_status"] == "REVIEW REQUIRED"


def test_validation_detects_negative_infinity():
    """Test detection of negative infinity in precipitation."""

    df = create_sample_dataset()
    df.loc[0, "precip_mm"] = float("-inf")

    summary = generate_validation_summary(df)

    assert summary["invalid_values"]["precip_mm"] == 1
    assert summary["overall_status"] == "REVIEW REQUIRED"


# --------------------------------------------------
# DATASET INSPECTION TESTS
# --------------------------------------------------

def test_inspect_dataset_structure():
    """Test dataset structure inspection."""

    df = create_sample_dataset()
    result = inspect_dataset_structure(df)

    assert result["total_rows"] == 2
    assert result["total_columns"] == 9
    assert result["unique_locations"] == 2
    assert result["unique_countries"] == 1
    assert result["duplicate_rows"] == 0


def test_inspect_dataset_date_range():
    """Test date range extraction."""

    df = create_sample_dataset()
    result = inspect_dataset_structure(df)

    assert result["date_range"] is not None
    assert result["date_range"]["start"] == "2026-12-01 00:00:00"
    assert result["date_range"]["end"] == "2026-12-02 00:00:00"


# --------------------------------------------------
# DATA DICTIONARY TESTS
# --------------------------------------------------

def test_generate_data_dictionary():
    """Test data dictionary generation."""

    df = create_sample_dataset()
    dictionary = generate_data_dictionary(df)

    assert not dictionary.empty

    assert "column_name" in dictionary.columns
    assert "actual_dtype" in dictionary.columns
    assert "expected_dtype" in dictionary.columns
    assert "null_percentage" in dictionary.columns
    assert "description" in dictionary.columns

    assert "temperature_celsius" in (
        dictionary["column_name"].values
    )


def test_data_dictionary_missing_values():
    """Test null count in data dictionary."""

    df = create_sample_dataset()
    df.loc[0, "humidity"] = None

    dictionary = generate_data_dictionary(df)

    humidity_row = dictionary[
        dictionary["column_name"] == "humidity"
    ]

    assert humidity_row.iloc[0]["null_count"] == 1
    assert humidity_row.iloc[0]["null_percentage"] == 50.0


# --------------------------------------------------
# MAIN EXECUTION
# --------------------------------------------------

if __name__ == "__main__":

    print("AtmoSync Data Loader Unit Tests")
    print("Run using: py -3.13 -m pytest -v")
