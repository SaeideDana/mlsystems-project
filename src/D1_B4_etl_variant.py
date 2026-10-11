"""Small pandas ETL variant for Lab 1 Block 4 / D6."""

from pathlib import Path

import duckdb
import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
WAREHOUSE = ROOT / "warehouse.duckdb"

GREEN_SOURCE = ROOT / "data" / "raw" / "green_tripdata_2026-01.parquet"
ZONES_SOURCE = ROOT / "data" / "raw" / "taxi_zone_lookup.csv"


def connect() -> duckdb.DuckDBPyConnection:
    """Open DuckDB with the required project resource limits."""
    con = duckdb.connect(str(WAREHOUSE))
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")
    return con


def extract_green() -> pd.DataFrame:
    """Read only the Green Taxi columns needed by the ETL variant."""
    columns = [
        "lpep_pickup_datetime",
        "lpep_dropoff_datetime",
        "VendorID",
        "passenger_count",
        "trip_distance",
        "RatecodeID",
        "PULocationID",
        "DOLocationID",
        "payment_type",
        "fare_amount",
        "total_amount",
        "trip_type",
    ]

    return pd.read_parquet(
        GREEN_SOURCE,
        columns=columns,
    )


def extract_zones() -> pd.DataFrame:
    """Read the taxi-zone lookup needed for the joins."""
    return pd.read_csv(
        ZONES_SOURCE,
        usecols=[
            "LocationID",
            "Borough",
            "Zone",
            "service_zone",
        ],
    )


def transform(
    trips: pd.DataFrame,
    zones: pd.DataFrame,
) -> tuple[pd.DataFrame, int]:
    """Rename columns, drop zero-passenger trips and join zone metadata."""
    transformed = trips.rename(
        columns={
            "lpep_pickup_datetime": "pickup_datetime",
            "lpep_dropoff_datetime": "dropoff_datetime",
            "VendorID": "vendor_id",
            "RatecodeID": "rate_code_id",
            "PULocationID": "pickup_location_id",
            "DOLocationID": "dropoff_location_id",
        }
    )

    zero_passenger_rows = int(
        (transformed["passenger_count"] == 0).sum()
    )

    pickup_zones = zones.rename(
        columns={
            "LocationID": "pickup_location_id",
            "Borough": "pickup_borough",
            "Zone": "pickup_zone",
            "service_zone": "pickup_service_zone",
        }
    )

    dropoff_zones = zones.rename(
        columns={
            "LocationID": "dropoff_location_id",
            "Borough": "dropoff_borough",
            "Zone": "dropoff_zone",
            "service_zone": "dropoff_service_zone",
        }
    )

    transformed = transformed.merge(
        pickup_zones,
        on="pickup_location_id",
        how="left",
        validate="many_to_one",
    )

    transformed = transformed.merge(
        dropoff_zones,
        on="dropoff_location_id",
        how="left",
        validate="many_to_one",
    )

    return transformed, zero_passenger_rows


def load(
    con: duckdb.DuckDBPyConnection,
    trips: pd.DataFrame,
) -> None:
    """Replace etl.trips with the transformed DataFrame."""
    con.execute("CREATE SCHEMA IF NOT EXISTS etl")

    con.register("etl_trips_df", trips)

    try:
        con.execute(
            "CREATE OR REPLACE TABLE etl.trips "
            "AS SELECT * FROM etl_trips_df"
        )
    finally:
        con.unregister("etl_trips_df")


def main() -> None:
    """Run the D6 pandas ETL pipeline."""
    print("Extracting Green Taxi January 2026 ...")

    trips = extract_green()
    zones = extract_zones()

    source_rows = len(trips)

    print(f"Source rows: {source_rows:,}")

    print("\nTransforming before load ...")

    clean_trips, zero_passenger_rows = transform(
        trips,
        zones,
    )

    transformed_rows = len(clean_trips)

    assert transformed_rows == source_rows

    print(
        f"passenger_count = 0 rows kept: "
        f"{zero_passenger_rows:,}"
    )

    print(
        f"Rows after transformation: "
        f"{transformed_rows:,}"
    )

    print("\nLoading etl.trips ...")

    con = connect()

    try:
        load(con, clean_trips)

        loaded_rows = con.execute(
            "SELECT count(*) FROM etl.trips"
        ).fetchone()[0]

        assert loaded_rows == transformed_rows

        print(f"etl.trips: {loaded_rows:,} rows")

    finally:
        con.close()


if __name__ == "__main__":
    main()