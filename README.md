# DataClean AI

Upload a dataset, review recommended fixes, watch the cleaning run live, and download clean, model-ready data.

> A student project. It has not had a professional security review, so don't use it for sensitive data.

## Screenshots

### Home
![Home page](docs/images/Homepage.png)

### Dashboard
![Dashboard](docs/images/Dashboard.png)

### Workspace
![Workspace](docs/images/WorkSpace.png)

## Features

- Upload CSV, Excel (.xlsx, .xls) and JSON files. The original file is never changed.
- Data profiling: missing values, duplicates, data types, unique values, and a data quality score.
- Explainable recommendations based on statistical rules. You approve or reject each one.
- Cleaning operations: trimming text, number and date conversion, duplicate removal, mean, median, mode and KNN imputation, outlier capping, scaling and one-hot encoding.
- Isolation Forest flags unusual rows in an `is_anomaly` column. It never deletes rows.
- Live job progress with Flask-SocketIO, including cancel.
- Before and after comparison of rows, missing values, duplicates and quality score.
- Exports: cleaned CSV, Excel and JSON, a cleaning report, and a scikit-learn preprocessing pipeline (fitted on a training split only, to avoid data leakage).
- Accounts (signup, login, logout), a dashboard with charts, and job history.
- Light and dark themes.

## Tech stack

- **Backend:** Python, Flask, Flask-SocketIO, Pandas, NumPy, scikit-learn, Celery (optional), Redis (optional)
- **Database:** SQLite for local use, Supabase PostgreSQL when `DATABASE_URL` is set
- **Frontend:** HTML, CSS, JavaScript, Chart.js, Socket.IO client, GSAP

## Project structure

```
app/
  __init__.py     Flask app, upload and download routes
  web.py          Accounts, jobs, Socket.IO events
  tasks.py        Background job logic (Celery task and thread runner)
  engine.py       Profiling, recommendations, cleaning, ML pipeline
  repo.py         Database access (SQLite or PostgreSQL)
  templates/      index.html (single-page interface)
  static/         ui.css, ui.js
tests/            Automated tests
config.py         Settings read from environment variables
run.py            Local development server
wsgi.py           Production entry point (Gunicorn)
check_db.py       Checks the database connection
render.yaml       Render deployment settings
```

## Run locally (Windows)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

Open http://127.0.0.1:5000 and sign up.

Without any settings, the app stores accounts and history in a local SQLite file (`instance/app.db`).

`.env` files are not loaded automatically. Set variables in your terminal instead, for example:

```powershell
$env:SECRET_KEY = "a-long-random-text"
```

## Use a Supabase database

1. Create a Supabase project and copy the **Session pooler** connection string from **Connect**.
2. Replace the password placeholder with your database password. Use letters and numbers only, or special characters will break the string.
3. Set it in your terminal, then run the app:

```powershell
$env:DATABASE_URL = "your-connection-string"
python run.py
```

4. Check the connection:

```powershell
python check_db.py
```

The app creates the `users` and `jobs` tables itself. Only accounts and job history go to Supabase. Uploaded and cleaned files stay on the server's disk.

Never commit your connection string or password to GitHub.

## Optional: Celery and Redis

Without `REDIS_URL`, jobs run in a background thread of the web server, which is fine for one user or a small demo.

To use Celery workers instead, start Redis (on Windows: `docker run -p 6379:6379 redis`), then run these in separate terminals:

```powershell
$env:REDIS_URL = "redis://localhost:6379/0"
celery -A app.tasks.celery worker --pool=solo --loglevel=info
```

```powershell
$env:REDIS_URL = "redis://localhost:6379/0"
python run.py
```

The web server and the worker must share the same files, so run both on one machine.

## Settings

| Variable | Purpose | Default |
|---|---|---|
| `SECRET_KEY` | Signs login sessions | Generated and saved in `instance/` |
| `DATABASE_URL` | PostgreSQL connection string | Not set (uses SQLite) |
| `REDIS_URL` | Turns on Celery and Redis | Not set (uses threads) |
| `DATA_DIR` | Where files are stored | `instance/` |
| `MAX_UPLOAD_MB` | Largest upload | 10 |
| `MAX_ROWS` | Most rows per dataset | 100000 |
| `COOKIE_SECURE` | Set to `1` when using HTTPS | Off |

Datasets are also limited to 200 columns.

## Run the tests

```powershell
python -m pytest
```

## Deploy on Render

1. Push this project to a private GitHub repository. `instance/` and `.env` are ignored by `.gitignore`.
2. In Render, choose **New**, then **Blueprint**, and select the repository.
3. Paste your `DATABASE_URL` when asked.
4. Open the address Render gives you. HTTPS is automatic.

Notes:
- Jobs run in background threads inside the single web service, and files are kept on the attached disk (a paid-instance feature).
- Run only one web instance, because the files live on one disk.
- To allow bigger files, raise `MAX_UPLOAD_MB` and `MAX_ROWS` in Render's **Environment** tab and use an instance with more memory. Pandas needs roughly 10 times the file size in RAM.
- Celery and Redis on Render would need shared file storage, such as Supabase Storage, which is not built yet.

## Known limitations

- Recommendations are statistical rules, not a trained model.
- No password reset or email verification.
- Local development server by default. Use Gunicorn or a host such as Render for public use.
- Uploads older than a day are removed on a later upload.
- Charts, fonts and Socket.IO load from the internet, so the browser needs a connection.
- The preprocessing pipeline includes every numeric and low-cardinality text column, so remove your target column first.
- Only load `.joblib` pipeline files that you created yourself.
- Not yet built: Supabase Storage for files, notifications, and detailed settings pages.