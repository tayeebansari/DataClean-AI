from app import repo
from config import Config

if not repo.URL:
    raise SystemExit("NOT CONNECTED: DATABASE_URL is not set in this window, so the app uses SQLite.")
try:
    repo.init(Config.DATA_DIR)
    for table in ("users", "jobs"):
        n = repo.q(Config.DATA_DIR, f"select count(*) as n from {table}")[0]["n"]
        print(f"{table}: {n} rows")
    print("CONNECTED to PostgreSQL")
except Exception as e:
    print("FAILED:", e)
