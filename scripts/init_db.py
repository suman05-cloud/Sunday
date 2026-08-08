"""Create Sunday's database and memory table using settings from .env."""
from pathlib import Path
import sys
import mysql.connector

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sunday.settings import get_settings

def main():
    settings = get_settings()
    schema = (Path(__file__).resolve().parents[1] / "sql" / "schema.sql").read_text(encoding="utf-8")
    db = mysql.connector.connect(host=settings.mysql_host, port=settings.mysql_port,
        user=settings.mysql_user, password=settings.mysql_password)
    try:
        with db.cursor() as cur:
            for statement in schema.split(";"):
                if statement.strip(): cur.execute(statement)
        db.commit()
    finally:
        db.close()
    print(f"Database '{settings.mysql_database}' is initialized.")

if __name__ == "__main__":
    main()

