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
    "_loaded_at": "TIMESTAMP WITH TIME ZONE",
    "_file_sha256": "VARCHAR",
}

# One row per completed attempt: loaded, skipped or quarantined. A crash leaves no row.
LOAD_LOG_COLUMNS: dict[str, str] = {
    "file_name": "VARCHAR",
    "month": "DATE",  # NULL for the zone lookup, which has no month
    "loaded_at": "TIMESTAMP WITH TIME ZONE",
    "row_count": "BIGINT",  # rows loaded by this attempt; NULL if none were
    "file_sha256": "VARCHAR",
    "status": "VARCHAR",  # one of the `STATUS_` values below
    "detail": "VARCHAR",  # why a file was quarantined
    "extra_columns": "VARCHAR[]",  # A list of text; unknown column names found in file.
}


# Known for every attempt, whatever its status
# Can't be changed by accident at runtime
LOAD_LOG_NOT_NULL: frozenset[str] = frozenset(
    {"file_name", "loaded_at", "file_sha256", "status"}
)


# The only values allowed in the load log's status column
STATUS_LOADED = "loaded"
STATUS_SKIPPED = "skipped"  # same hash as the last loaded file
STATUS_QUARANTINED = "quarantined"
