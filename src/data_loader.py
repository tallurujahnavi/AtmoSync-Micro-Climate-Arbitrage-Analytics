"""
AtmoSync: Micro-Climate Arbitrage Analytics
Module: data_loader.py
Description: Robust data loading and structural inspection
             with climate data validation.
"""

import os
from pathlib import Path
from typing import Dict, Tuple, Optional

import pandas as pd


DATA_DICTIONARY_DEFINITIONS = {
    "country": ("object", "Name of the country", "Categorical"),
    "location_name": ("object", "Name of the monitored city/location", "Categorical"),
    "region": ("object", "State/Administrative region or province", "Categorical"),
    "latitude": ("float64", "Geographical latitude coordinate", "Degrees (-90 to +90)"),
    "longitude": ("float64", "Geographical longitude coordinate", "Degrees (-180 to +180)"),
    "timezone": ("object", "Local IANA timezone", "Timezone string"),
    "last_updated_epoch": ("int64", "Unix timestamp of weather measurement", "Epoch seconds"),
    "last_updated": ("object", "Local observation timestamp", "Datetime string"),
    "temperature_celsius": ("float64", "Ambient air temperature", "°C"),
    "temperature_fahrenheit": ("float64", "Ambient air temperature", "°F"),
    "condition_text": ("object", "Weather condition description", "Text"),
    "wind_mph": ("float64", "Wind speed", "mph"),
    "wind_kph": ("float64", "Wind speed", "km/h"),
    "wind_degree": ("int64", "Wind direction", "Degrees (0-360)"),
    "wind_direction": ("object", "Wind direction compass point", "Compass string"),
    "pressure_mb": ("float64", "Atmospheric pressure", "Millibars (hPa)"),
    "pressure_in": ("float64", "Atmospheric pressure", "Inches of Hg"),
    "precip_mm": ("float64", "Precipitation accumulation", "Millimeters (mm)"),
    "precip_in": ("float64", "Precipitation accumulation", "Inches"),
    "humidity": ("int64", "Relative atmospheric humidity", "%"),
    "cloud": ("int64", "Cloud cover percentage", "%"),
    "feels_like_celsius": ("float64", "Apparent temperature", "°C"),
    "feelslike_celsius": ("float64", "Apparent temperature", "°C"),
    "visibility_km": ("float64", "Horizontal visibility", "Kilometers (km)"),
    "uv_index": ("float64", "Solar ultraviolet radiation index", "Index (0-12+)"),
    "gust_kph": ("float64", "Peak wind gust speed", "km/h"),
    "air_quality_PM2.5": ("float64", "Fine particulate matter", "µg/m³"),
    "air_quality_PM10": ("float64", "Coarse particulate matter", "µg/m³"),
    "air_quality_Carbon_Monoxide": ("float64", "Carbon monoxide concentration", "µg/m³"),
    "air_quality_Ozone": ("float64", "Ozone concentration", "µg/m³"),
}


REQUIRED_CLIMATE_COLUMNS = [
    "location_name",
    "latitude",
    "longitude",
    "temperature_celsius",
    "humidity",
    "precip_mm",
    "uv_index",
]


CLIMATE_VALIDATION_RANGES = {
    "latitude": (-90, 90),
    "longitude": (-180, 180),
    "temperature_celsius": (-90, 60),
    "humidity": (0, 100),
    "precip_mm": (0, None),
    "uv_index": (0, 20),
}
def find_dataset_path(
    preferred_path: str = "data/raw/GlobalWeatherRepository.csv"
) -> Tuple[str, bool]:
    """Locate the real dataset or fall back to synthetic data."""

    base_dir = Path(__file__).resolve().parent.parent
    kaggle_csv = base_dir / preferred_path
    synthetic_csv = base_dir / "data/raw/sample_SYNTHETIC.csv"

    if kaggle_csv.exists():
        return str(kaggle_csv), False

    if synthetic_csv.exists():
        return str(synthetic_csv), True

    raise FileNotFoundError(
        f"No dataset found at {kaggle_csv} or {synthetic_csv}. "
        "Please place 'GlobalWeatherRepository.csv' into 'data/raw/'."
    )



def _count_invalid_values(
    series: pd.Series,
    minimum: float,
    maximum: Optional[float],
) -> int:
    """Count non-numeric, infinite, and out-of-range values."""

    numeric = pd.to_numeric(series, errors="coerce")

    invalid = (
        (series.notna() & numeric.isna())
        | numeric.isin([float("inf"), float("-inf")])
        | (numeric < minimum)
    )

    if maximum is not None:
        invalid |= numeric > maximum

    return int(invalid.sum())


def generate_validation_summary(df: pd.DataFrame) -> Dict:
    """Generate a summary report of dataset validation."""

    if not isinstance(df, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    if df.empty:
        raise ValueError("Dataset is empty.")

    missing_required = [
        col for col in REQUIRED_CLIMATE_COLUMNS
        if col not in df.columns
    ]

    invalid_values = {
        col: _count_invalid_values(df[col], minimum, maximum)
        for col, (minimum, maximum) in CLIMATE_VALIDATION_RANGES.items()
        if col in df.columns
    }

    missing_total = int(df.isna().sum().sum())
    duplicate_total = int(df.duplicated().sum())

    has_invalid = any(
        count > 0 for count in invalid_values.values()
    )

    status = (
        "REVIEW REQUIRED"
        if missing_required or missing_total
        or duplicate_total or has_invalid
        else "PASSED"
    )

    return {
        "total_rows": int(len(df)),
        "total_columns": int(len(df.columns)),
        "missing_required_columns": missing_required,
        "total_missing_values": missing_total,
        "duplicate_rows": duplicate_total,
        "invalid_values": invalid_values,
        "overall_status": status,
    }
def load_dataset(
    file_path: Optional[str] = None,
) -> Tuple[pd.DataFrame, bool]:
    """
    Load the climate dataset and perform data quality checks.

    Returns:
        DataFrame and a Boolean indicating whether data is synthetic.
    """

    if file_path is None:
        file_path, is_synthetic = find_dataset_path()
    else:
        is_synthetic = "synthetic" in Path(file_path).name.lower()

    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"Dataset not found: {path}")

    if path.suffix.lower() != ".csv":
        raise ValueError("Only CSV files are supported.")

    if path.stat().st_size == 0:
        raise ValueError("Dataset file is empty.")

    try:
        df = pd.read_csv(path)
    except pd.errors.EmptyDataError:
        raise ValueError("CSV file contains no data.")
    except pd.errors.ParserError as error:
        raise ValueError(f"Unable to parse CSV file: {error}")

    if df.empty:
        raise ValueError("Dataset contains no rows.")

    if df.columns.duplicated().any():
        duplicate_columns = df.columns[df.columns.duplicated()].tolist()
        raise ValueError(
            f"Duplicate column names found: {duplicate_columns}"
        )

    missing_columns = [
        col for col in REQUIRED_CLIMATE_COLUMNS
        if col not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Required climate columns are missing: {missing_columns}"
        )

    print(f"\nDataset loaded successfully: {path.name}")
    print(f"Rows: {len(df)}")
    print(f"Columns: {len(df.columns)}")

    # Validate numeric climate columns
    for column, (minimum, maximum) in CLIMATE_VALIDATION_RANGES.items():

        if column not in df.columns:
            continue

        invalid_count = _count_invalid_values(
            df[column],
            minimum,
            maximum
        )

        if invalid_count > 0:
            print(
                f"WARNING: {column} contains "
                f"{invalid_count} invalid values."
            )

        # Convert values into numeric format
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

    # Check missing values
    missing_values = int(df.isna().sum().sum())

    if missing_values > 0:
        print(
            f"WARNING: Dataset contains "
            f"{missing_values} missing values."
        )

    # Check duplicate records
    duplicate_count = int(df.duplicated().sum())

    if duplicate_count > 0:
        print(
            f"WARNING: Dataset contains "
            f"{duplicate_count} duplicate rows."
        )

    print(
        "Dataset type:",
        "Synthetic Data" if is_synthetic else "Real Dataset"
    )

    return df, is_synthetic
def inspect_dataset_structure(df: pd.DataFrame) -> Dict:
    """
    Inspect the structure and quality of the climate dataset.

    Returns:
        Dictionary containing dataset information.
    """

    if not isinstance(df, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    if df.empty:
        raise ValueError("Cannot inspect an empty dataset.")

    # Identify date-related columns
    date_columns = [
        column for column in df.columns
        if "date" in column.lower()
        or "time" in column.lower()
    ]

    # Extract date range
    date_range = None

    for column in date_columns:
        parsed_dates = pd.to_datetime(
            df[column],
            errors="coerce"
        ).dropna()

        if not parsed_dates.empty:
            date_range = {
                "start": str(parsed_dates.min()),
                "end": str(parsed_dates.max()),
            }
            break

    # Count unique locations
    locations = (
        int(df["location_name"].nunique())
        if "location_name" in df.columns
        else 0
    )

    # Count unique countries
    countries = (
        int(df["country"].nunique())
        if "country" in df.columns
        else 0
    )

    # Missing values by column
    missing_values = df.isna().sum()
    missing_summary = {
        column: int(count)
        for column, count in missing_values.items()
        if count > 0
    }

    # Duplicate records
    duplicate_rows = int(df.duplicated().sum())

    return {
        "total_rows": int(df.shape[0]),
        "total_columns": int(df.shape[1]),
        "column_names": df.columns.tolist(),
        "date_columns": date_columns,
        "date_range": date_range,
        "unique_locations": locations,
        "unique_countries": countries,
        "missing_values": missing_summary,
        "total_missing_values": int(missing_values.sum()),
        "duplicate_rows": duplicate_rows,
        "memory_usage_kb": round(
            df.memory_usage(deep=True).sum() / 1024, 2
        ),
    }
def generate_data_dictionary(df: pd.DataFrame) -> pd.DataFrame:
    """
    Generate a detailed data dictionary for the climate dataset.

    Includes column names, data types, missing values,
    sample values, units, and descriptions.
    """

    if not isinstance(df, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    if df.empty:
        raise ValueError("Cannot generate a data dictionary for an empty dataset.")

    dictionary_records = []

    for column in df.columns:

        # Get metadata from predefined definitions
        metadata = DATA_DICTIONARY_DEFINITIONS.get(
            column,
            (
                str(df[column].dtype),
                "Description not available",
                "Not specified"
            )
        )

        expected_dtype, description, unit = metadata

        # Calculate missing values
        null_count = int(df[column].isna().sum())

        null_percentage = round(
            (null_count / len(df)) * 100, 2
        )

        # Get a sample value
        sample_values = df[column].dropna()

        sample_value = (
            str(sample_values.iloc[0])
            if not sample_values.empty
            else "No available value"
        )

        dictionary_records.append({
            "column_name": column,
            "actual_dtype": str(df[column].dtype),
            "expected_dtype": expected_dtype,
            "non_null_count": int(df[column].count()),
            "null_count": null_count,
            "null_percentage": null_percentage,
            "sample_value": sample_value,
            "unit": unit,
            "description": description,
        })

    return pd.DataFrame(dictionary_records)
if __name__ == "__main__":

    print("\n" + "=" * 60)
    print("ATMOSYNC - MICRO-CLIMATE DATA ANALYSIS")
    print("=" * 60)

    try:
        # Step 1: Load dataset
        df, is_synthetic = load_dataset()

        # Step 2: Inspect dataset structure
        print("\n--- DATASET STRUCTURE ---")

        structure = inspect_dataset_structure(df)

        for key, value in structure.items():
            print(f"{key}: {value}")

        # Step 3: Generate data dictionary
        print("\n--- DATA DICTIONARY ---")

        data_dictionary = generate_data_dictionary(df)

        print(data_dictionary.to_string(index=False))

        # Step 4: Generate validation summary
        print("\n--- CLIMATE DATA VALIDATION SUMMARY ---")

        validation = generate_validation_summary(df)

        for key, value in validation.items():
            print(f"{key}: {value}")

        # Step 5: Display dataset type
        print("\n--- DATA SOURCE ---")

        if is_synthetic:
            print("Synthetic sample dataset")
        else:
            print("Kaggle Global Weather Repository dataset")

        print("\nData inspection completed successfully.")

    except (FileNotFoundError, ValueError, TypeError) as error:
        print(f"\nDATA ERROR: {error}")

    except Exception as error:
        print(f"\nUNEXPECTED ERROR: {error}")