# DataClean AI
Upload, profile, review rule-based recommendations, clean and export tabular data.

## Run (Windows)
    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    python run.py
Open http://127.0.0.1:5000. Test with `python -m pytest`.
Set SECRET_KEY as an environment variable (.env files are not loaded).

## Live processing with Celery and Redis
Start Redis (on Windows: `docker run -p 6379:6379 redis`). In the web and worker terminals run `set REDIS_URL=redis://localhost:6379/0` (PowerShell: `$env:REDIS_URL="..."`), then:

    celery -A app.tasks.celery worker --pool=solo --loglevel=info
    python run.py

Without REDIS_URL, jobs run in a background thread of the web server.

## Structure
app/__init__.py (files), app/web.py (auth, jobs, Socket.IO), app/tasks.py (worker), app/engine.py (processing), app/repo.py (SQLite), app/templates (UI), tests.

## Limits
10 MB, 100,000 rows, 200 columns. Local development server, not hardened for public hosting.
Uploads older than a day are removed on a later upload; accounts and history stay in instance/app.db.
No password reset. Charts and Socket.IO load from cdnjs, so the browser needs internet.
The pipeline includes every numeric and low-cardinality text column, so remove your target column first.
Only load .joblib files you created.

## Supabase
Replace app/repo.py (accounts, jobs) and the file handling in app/__init__.py.

## Deploy on Render
1. Push this folder to a private GitHub repository (`instance/` and `.env` are ignored).
2. In Render choose New, Blueprint, and select the repository. Paste DATABASE_URL (Supabase session pooler string) when asked.
3. Open the URL Render gives you (HTTPS is automatic).
Jobs run in background threads inside the single web service, with files on the attached disk (a paid-instance feature).
Do not add more than one web instance or worker: files live on one disk.
To raise limits, set MAX_UPLOAD_MB and MAX_ROWS in Render's Environment tab and use an instance with enough memory (pandas needs roughly 10 times the file size in RAM).
Celery and Redis need shared storage such as Supabase Storage, which is not built yet.
