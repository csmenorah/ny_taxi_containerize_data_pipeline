import os
from pathlib import Path

import click
import pandas as pd
from sqlalchemy import create_engine
from tqdm.auto import tqdm

DTYPE = {
    "VendorID": "Int64",
    "store_and_fwd_flag": "string",
    "RatecodeID": "Int64",
    "PULocationID": "Int64",
    "DOLocationID": "Int64",
    "passenger_count": "Int64",
    "trip_distance": "float64",
    "fare_amount": "float64",
    "extra": "float64",
    "mta_tax": "float64",
    "tip_amount": "float64",
    "tolls_amount": "float64",
    "ehail_fee": "float64",
    "improvement_surcharge": "float64",
    "total_amount": "float64",
    "payment_type": "Int64",
    "trip_type": "Int64",
    "congestion_surcharge": "float64",
}

PARSE_DATES = [
    "lpep_pickup_datetime",
    "lpep_dropoff_datetime",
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


@click.command(help="Ingest NYC green taxi CSV data into PostgreSQL in chunks.")
@click.option(
    "--pg-user",
    "--pg_user",
    "pg_user",
    envvar="pg_user",
    required=True,
    help="PostgreSQL username (defaults to pg_user env var / .env).",
)
@click.option(
    "--pg-password",
    "--pg_password",
    "pg_password",
    envvar="pg_password",
    required=True,
    help="PostgreSQL password (defaults to pg_password env var / .env).",
)
@click.option(
    "--pg-host",
    "--pg_host",
    "pg_host",
    envvar="pg_host",
    default="localhost",
    show_default=True,
    help="PostgreSQL host.",
)
@click.option(
    "--pg-port",
    "--pg_port",
    "pg_port",
    envvar="pg_port",
    type=int,
    default=5432,
    show_default=True,
    help="PostgreSQL port.",
)
@click.option(
    "--pg-db",
    "--pg_db",
    "pg_db",
    envvar="pg_db",
    default="ny_taxi",
    show_default=True,
    help="PostgreSQL database name.",
)
@click.option(
    "--table",
    default="green_taxi_data",
    show_default=True,
    help="Target table name.",
)
@click.option(
    "--file",
    "file_path",
    default=str(PROJECT_ROOT / "data" / "green_tripdata_2021-01.csv.gz"),
    show_default=True,
    help="Path to the CSV/CSV.GZ data file.",
)
@click.option(
    "--chunksize",
    type=int,
    default=10000,
    show_default=True,
    help="Number of rows per chunk.",
)
def main(
    pg_user: str,
    pg_password: str,
    pg_host: str,
    pg_port: int,
    pg_db: str,
    table: str,
    file_path: str,
    chunksize: int,
) -> None:
    engine = create_engine(
        f"postgresql+psycopg://{pg_user}:{pg_password}"
        f"@{pg_host}:{pg_port}/{pg_db}"
    )

    df_iter = pd.read_csv(
        file_path,
        dtype=DTYPE,
        parse_dates=PARSE_DATES,
        iterator=True,
        chunksize=chunksize,
    )

    # Create table schema and insert first chunk
    first_chunk = next(df_iter)
    first_chunk.head(0).to_sql(
        name=table,
        con=engine,
        if_exists="replace",
    )
    click.echo(f"Table '{table}' created")

    first_chunk.to_sql(
        name=table,
        con=engine,
        if_exists="append",
    )
    click.echo(f"Inserted first chunk: {len(first_chunk)}")

    # Insert remaining chunks
    for df_chunk in tqdm(df_iter):
        df_chunk.to_sql(
            name=table,
            con=engine,
            if_exists="append",
        )
        click.echo(f"Inserted chunk: {len(df_chunk)}")


if __name__ == "__main__":
    load_dotenv()
    main()
