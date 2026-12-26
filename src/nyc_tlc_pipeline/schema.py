"""Expected columns and DuckDB types for the raw and ops tables"""

# Names keep TLC's exact spelling, e.g. Airport_fee
TRIP_COLUMNS: dict[str, str] = {
    "VendorID": "INTEGER",
    "tpep_pickup_datetime": "TIMESTAMP",
    "tpep_dropoff_datetime": "TIMESTAMP",
    "passenger_count": "BIGINT",
    "trip_distance": "DOUBLE",
    "RatecodeID": "BIGINT",
    "store_and_fwd_flag": "VARCHAR",
    "PULocationID": "INTEGER",
    "DOLocationID": "INTEGER",
    "payment_type": "BIGINT",
    "fare_amount": "DOUBLE",
    "extra": "DOUBLE",
    "mta_tax": "DOUBLE",
    "tip_amount": "DOUBLE",
    "tolls_amount": "DOUBLE",
    "improvement_surcharge": "DOUBLE",
    "total_amount": "DOUBLE",
    "congestion_surcharge": "DOUBLE",
    "Airport_fee": "DOUBLE",
    "cbd_congestion_fee": "DOUBLE",  # added in 2025-01
    "request_source": "VARCHAR",  # added in 2026-06
}

# Allowed to be absent from a file; loaded as NULL
OPTIONAL_COLUMNS: frozenset[str] = frozenset({"cbd_congestion_fee", "request_source"})

# Added by the pipeline, not by TLC
METADATA_COLUMNS: dict[str, str] = {
    "_month": "DATE",  # month of the file, not of the pickup
    "_loaded_at": "TIMESTAMPTZ",
    "_file_sha256": "VARCHAR",
}

# One row per load attempt
LOAD_LOG_COLUMNS: dict[str, str] = {
    "month": "DATE",
    "loaded_at": "TIMESTAMPTZ",
    "row_count": "BIGINT",
    "file_sha256": "VARCHAR",
    "status": "VARCHAR",
    "extra_columns": "VARCHAR[]",  # A list of text; unknown column names found in file.
}
