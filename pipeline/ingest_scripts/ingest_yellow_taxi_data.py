import argparse
import os
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine
from tqdm.auto import tqdm

DTYPE = {
    "VendorID": "Int64",
    "passenger_count": "Int64",
    "trip_distance": "float64",
    "RatecodeID": "Int64",
    "store_and_fwd_flag": "string",
    "PULocationID": "Int64",
    "DOLocationID": "Int64",
    "payment_type": "Int64",
    "fare_amount": "float64",
    "extra": "float64",
    "mta_tax": "float64",
    "tip_amount": "float64",
    "tolls_amount": "float64",
    "improvement_surcharge": "float64",
    "total_amount": "float64",
    "congestion_surcharge": "float64",
}

PARSE_DATES = [
    "tpep_pickup_datetime",
    "tpep_dropoff_datetime",
]

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def load_dotenv(path: str | Path | None = None) -> None:
    """Load key=value pairs from a .env file without overriding existing env vars."""
    candidates = [Path(path)] if path is not None else [Path(".env"), PROJECT_ROOT / ".env"]
    env_file = next((p for p in candidates if p.is_file()), None)
    if env_file is None:
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Ingest NYC yellow taxi CSV data into PostgreSQL in chunks."
    )
    parser.add_argument(
        "--pg_user", "--pg-user",
        default=os.getenv("pg_user"),
        help="PostgreSQL username (defaults to pg_user env var / .env)",
    )
    parser.add_argument(
        "--pg_password", "--pg-password",
        default=os.getenv("pg_password"),
        help="PostgreSQL password (defaults to pg_password env var / .env)",
    )
    parser.add_argument(
        "--pg_host", "--pg-host",
        default=os.getenv("pg_host", "localhost"),
        help="PostgreSQL host (default: localhost)",
    )
    parser.add_argument(
        "--pg_port", "--pg-port",
        type=int,
        default=int(os.getenv("pg_port", "5432")),
        help="PostgreSQL port (default: 5432)",
    )
    parser.add_argument(
        "--pg_db", "--pg-db",
        default=os.getenv("pg_db", "ny_taxi"),
        help="PostgreSQL database name (default: ny_taxi)",
    )
    parser.add_argument(
        "--table",
        default="yellow_taxi_data",
        help="Target table name (default: yellow_taxi_data)",
    )
    parser.add_argument(
        "--file",
        default=str(PROJECT_ROOT / "data" / "yellow_tripdata_2021-01.csv.gz"),
        help="Path to the CSV/CSV.GZ data file",
    )
    parser.add_argument(
        "--chunksize",
        type=int,
        default=100000,
        help="Number of rows per chunk (default: 100000)",
    )

    args = parser.parse_args()
    if not args.pg_user or not args.pg_password:
        parser.error(
            "Both --pg_user and --pg_password are required "
            "(pass via CLI flags, environment variables, or .env)."
        )
    return args


def main() -> None:
    load_dotenv()
    args = parse_args()

    engine = create_engine(
        f"postgresql+psycopg://{args.pg_user}:{args.pg_password}"
        f"@{args.pg_host}:{args.pg_port}/{args.pg_db}"
    )

    df_iter = pd.read_csv(
        args.file,
        dtype=DTYPE,
        parse_dates=PARSE_DATES,
        iterator=True,
        chunksize=args.chunksize,
    )

    # Create table schema and insert first chunk
    first_chunk = next(df_iter)
    first_chunk.head(0).to_sql(
        name=args.table,
        con=engine,
        if_exists="replace",
    )
    print(f"Table '{args.table}' created")

    first_chunk.to_sql(
        name=args.table,
        con=engine,
        if_exists="append",
    )
    print("Inserted first chunk:", len(first_chunk))

    # Insert remaining chunks
    for df_chunk in tqdm(df_iter):
        df_chunk.to_sql(
            name=args.table,
            con=engine,
            if_exists="append",
        )
        print("Inserted chunk:", len(df_chunk))


if __name__ == "__main__":
    main()
