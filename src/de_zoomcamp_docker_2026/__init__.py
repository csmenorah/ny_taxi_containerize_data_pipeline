from pathlib import Path
import sys

_PROJECT_ROOT = str(Path(__file__).resolve().parents[2])
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from pipeline.ingest_scripts import ingest_green_taxi_data as gtd
from pipeline.ingest_scripts import ingest_yellow_taxi_data as ytd


def main() -> None:
    gtd.load_dotenv()
    gtd.main(standalone_mode=False)
    ytd.main()


if __name__ == "__main__":
    main()
