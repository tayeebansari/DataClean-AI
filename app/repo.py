"""Uses Supabase Postgres if DATABASE_URL is set, otherwise SQLite."""
import os, sqlite3

URL = os.getenv("DATABASE_URL")

def q(root, sql, *args):
    if URL:
        import psycopg
        from psycopg.rows import dict_row
        with psycopg.connect(URL, row_factory=dict_row, sslmode="require",
                             prepare_threshold=None) as db:
            cur = db.execute(sql.replace("?", "%s"), args)
            return cur.fetchall() if cur.description else []
    db = sqlite3.connect(os.path.join(root, "app.db"), timeout=15)
    db.row_factory = sqlite3.Row
    try:
        with db:
            return [dict(r) for r in db.execute(sql, args)]
    finally:
        db.close()

def init(root):
    q(root, "create table if not exists users(id text primary key,name text,email text unique,pw text)")
    q(root, "create table if not exists jobs(id text primary key,uid text,did text,name text,"
            "status text,progress int,stage text,score real,rows int,issues int,"
            "created double precision)")
    if URL:  # block access through Supabase's public API
        q(root, "alter table users enable row level security")
        q(root, "alter table jobs enable row level security")
