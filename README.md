# NYC Taxi Data Ingestion Pipeline (Docker + PostgreSQL)

A containerized Python data engineering pipeline that ingests **NYC Green and Yellow Taxi** trip datasets (`.csv.gz`) in chunks into **PostgreSQL**, orchestrated with **Docker Compose** and inspectable via **pgAdmin 4**. Built with Python 3.13 and `uv`.

---

## Data Flow & Architecture

```mermaid
flowchart LR
    subgraph Host["Host Machine"]
        Data["data/*.csv.gz\n(Green & Yellow Taxi)"]
        Env[".env\n(DB Credentials)"]
    end

    subgraph Network["Docker Bridge Network (ny_taxi_network)"]
        subgraph Ingest["ny_taxi Container (Dockerfile.pipe)"]
            Entry["src/de_zoomcamp_docker_2026/__init__.py"]
            Green["ingest_green_taxi_data.py\n(Click CLI, 10k chunks)"]
            Yellow["ingest_yellow_taxi_data.py\n(Argparse CLI, 100k chunks)"]
            Entry --> Green --> Yellow
        end

        PG[("pgdatabase\npostgres:latest :5432\nDB: ny_taxi")]
        PGAdmin["pgadmin\ndpage/pgadmin4:latest :8080"]
    end

    subgraph Volumes["Docker Named Volumes"]
        PGVol[("ny_taxi_postgres_data\n/var/lib/postgresql")]
        AdminVol[("pgadmin_data\n/var/lib/pgadmin")]
    end

    Data -- "Read-only mount (/app/data:ro)" --> Ingest
    Env -- "env_file" --> Ingest
    Env -- "POSTGRES_USER / PASSWORD" --> PG
    Green -- "SQLAlchemy + psycopg2\ngreen_taxi_data" --> PG
    Yellow -- "SQLAlchemy + psycopg2\nyellow_taxi_data" --> PG
    PG --- PGVol
    PGAdmin -- "Query via pgdatabase:5432" --> PG
    PGAdmin --- AdminVol
```

> **Note:** `ny_taxi` waits for `pgdatabase` to pass its `pg_isready` healthcheck before starting, ingests both datasets sequentially, and exits cleanly (`restart: "no"`).

---

## Tech Stack

| Component | Technology |
| :--- | :--- |
| Language & Packaging | Python 3.13, `uv` (`uv_build`, `uv.lock`) |
| Data Processing | `pandas` (chunked CSV reading, nullable `Int64`, parsed `TIMESTAMP`s) |
| Database Driver & ORM | `SQLAlchemy`, `psycopg2-binary` |
| CLI & Progress | `click` (green taxi), `argparse` (yellow taxi), `tqdm` |
| Database & Admin UI | `postgres:latest`, `dpage/pgadmin4:latest` |
| Containerization | Docker (`Dockerfile.pipe`), Docker Compose (`docker-compose.yml`) |

---

## Project Structure

```text
.
├── Dockerfile.pipe                              # Image definition (target: ny_taxi)
├── docker-compose.yml                           # Orchestrates pgdatabase, pgadmin, and ny_taxi
├── pyproject.toml                               # Project metadata & dependencies
├── uv.lock                                      # Locked dependency tree
├── .python-version                              # Python 3.13
├── .env                                         # Local secrets (not committed)
├── data/
│   ├── green_tripdata_2021-01.csv.gz            # NYC Green Taxi dataset (Jan 2021)
│   └── yellow_tripdata_2021-01.csv.gz           # NYC Yellow Taxi dataset (Jan 2021)
├── src/
│   └── de_zoomcamp_docker_2026/
│       └── __init__.py                          # Package entrypoint (runs green then yellow)
└── pipeline/
    └── ingest_scripts/
        ├── ingest_green_taxi_data.py            # Click-based green taxi ingestion script
        └── ingest_yellow_taxi_data.py           # Argparse-based yellow taxi ingestion script
```

---

## Prerequisites

- [Docker](https://docs.docker.com/get-docker/) and Docker Compose v2 (`docker compose`)
- *(Optional, for local runs outside Docker)* Python 3.13+ and [uv](https://docs.astral.sh/uv/)

---

## Setup

### 1. Create a `.env` file

Create a `.env` file in the project root with your PostgreSQL credentials (and optional overrides):

```env
pg_user=root
pg_password=your_secure_password

# Optional overrides (shown with defaults)
# pg_db=ny_taxi
# pgadmin_email=admin@admin.com
# pgadmin_password=root
```

### 2. Download the Datasets (if not already in `data/`)

```bash
mkdir -p data

curl -fL -o ./data/green_tripdata_2021-01.csv.gz \
  https://github.com/DataTalksClub/nyc-tlc-data/releases/download/green/green_tripdata_2021-01.csv.gz

curl -fL -o ./data/yellow_tripdata_2021-01.csv.gz \
  https://github.com/DataTalksClub/nyc-tlc-data/releases/download/yellow/yellow_tripdata_2021-01.csv.gz
```

---

## Running with Docker Compose

### Build and run the full stack

```bash
docker compose up --build
```

This will:
1. Start `pgdatabase` (`postgres:latest`) and wait until it is healthy.
2. Start `pgadmin` (`dpage/pgadmin4:latest`) on port `8080`.
3. Build and run `ny_taxi`, which creates/replaces `green_taxi_data` and `yellow_taxi_data` and loads all chunks.

### Useful Compose commands

```bash
# Run in detached (background) mode
docker compose up -d --build

# Follow ingestion logs
docker compose logs -f ny_taxi

# Re-run only the ingestion job against an already-running Postgres
docker compose run --rm ny_taxi

# Stop containers (preserves Postgres and pgAdmin data volumes)
docker compose down

# Stop containers AND delete volumes (full reset)
docker compose down -v
```

### Building the `ny_taxi` image standalone

```bash
docker build -f Dockerfile.pipe --target ny_taxi -t ny-taxi:0.0.1 .
```

---

## Inspecting Data in pgAdmin 4

1. Open `http://localhost:8080` in your browser.
2. Sign in with `PGADMIN_DEFAULT_EMAIL` / `PGADMIN_DEFAULT_PASSWORD` (default: `admin@admin.com` / `root`).
3. Register a new server (**Servers → Register → Server**):
   - **Host name/address:** `pgdatabase`
   - **Port:** `5432`
   - **Maintenance database:** `ny_taxi`
   - **Username / Password:** values from your `.env`
4. Verify the ingested tables in Query Tool:

```sql
SELECT 'green_taxi_data' AS table_name, COUNT(*) AS row_count FROM green_taxi_data
UNION ALL
SELECT 'yellow_taxi_data' AS table_name, COUNT(*) AS row_count FROM yellow_taxi_data;
```

---

## Target Tables & Schema Conventions

| Table | Source File | Datetime Columns (`TIMESTAMP`) | Default Chunk Size |
| :--- | :--- | :--- | :--- |
| `green_taxi_data` | `data/green_tripdata_2021-01.csv.gz` | `lpep_pickup_datetime`, `lpep_dropoff_datetime` | `10,000` |
| `yellow_taxi_data` | `data/yellow_tripdata_2021-01.csv.gz` | `tpep_pickup_datetime`, `tpep_dropoff_datetime` | `100,000` |

- Integer ID/count columns use pandas nullable `"Int64"` so missing values map cleanly to PostgreSQL `NULL` (`BIGINT`).
- Datetime columns are parsed via `parse_dates` so SQLAlchemy stores them as `TIMESTAMP` rather than `TEXT`.
- `store_and_fwd_flag` uses `"string"` (`TEXT`), and fare/distance columns use `"float64"` (`DOUBLE PRECISION`).

---

## Running Locally (Without Docker for Python)

Ensure PostgreSQL is reachable (e.g., `docker compose up -d pgdatabase`), install dependencies, and run:

```bash
uv sync --locked

# Run both green and yellow ingestion sequentially
uv run de-zoomcamp-docker-2026

# Or run an individual script
uv run python pipeline/ingest_scripts/ingest_green_taxi_data.py
uv run python pipeline/ingest_scripts/ingest_yellow_taxi_data.py
```

### CLI Options (Supported by Both Scripts)

Both scripts accept hyphenated (`--pg-user`) or underscored (`--pg_user`) flags and fall back to environment variables / `.env`:

| Option | Env Var | Default | Description |
| :--- | :--- | :--- | :--- |
| `--pg-user` / `--pg_user` | `pg_user` | *(required)* | PostgreSQL username |
| `--pg-password` / `--pg_password` | `pg_password` | *(required)* | PostgreSQL password |
| `--pg-host` / `--pg_host` | `pg_host` | `localhost` | PostgreSQL hostname |
| `--pg-port` / `--pg_port` | `pg_port` | `5432` | PostgreSQL port |
| `--pg-db` / `--pg_db` | `pg_db` | `ny_taxi` | PostgreSQL database name |
| `--table` | — | `green_taxi_data` / `yellow_taxi_data` | Target PostgreSQL table |
| `--file` | — | `./data/<dataset>.csv.gz` | Path to `.csv` or `.csv.gz` file |
| `--chunksize` | — | `10000` (green) / `100000` (yellow) | Rows inserted per batch |

---

## Troubleshooting

- **Port `5432` or `8080` already in use:** Change the host-side port mapping in `docker-compose.yml` (for example, `"5433:5432"` or `"8085:80"`). Container-to-container traffic inside `ny_taxi_network` still uses `pgdatabase:5432`.
- **`FileNotFoundError` for `.csv.gz`:** Ensure both files exist in `./data/` (see **Setup → Download the Datasets**).
- **Missing credentials error:** Confirm `.env` is in the project root and defines `pg_user` and `pg_password`.
