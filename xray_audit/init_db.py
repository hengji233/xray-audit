from pathlib import Path
import sys

from .config import Settings
from .storage import apply_schema
from .storage_factory import check_storage_backend


def main() -> None:
    settings = Settings.from_env()
    check_storage_backend(settings.storage_backend)
    installed_schema = Path(sys.prefix) / "sql" / "schema.sql"
    source_schema = Path(__file__).resolve().parent.parent / "sql" / "schema.sql"
    schema_path = installed_schema if installed_schema.exists() else source_schema
    apply_schema(settings, str(schema_path))
    print("schema applied:", schema_path)


if __name__ == "__main__":
    main()
