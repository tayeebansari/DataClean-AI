import io, json, os, re, shutil, time, uuid
import pandas as pd
from werkzeug.middleware.proxy_fix import ProxyFix
from flask import Flask, abort, jsonify, render_template, request, send_file, session
from werkzeug.exceptions import HTTPException
from config import Config
from . import engine, web

def create_app():
    app = Flask(__name__); app.config.from_object(Config)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
    root = app.config["DATA_DIR"]; os.makedirs(root, exist_ok=True)

    def folder(did):
        if not re.fullmatch(r"[0-9a-f]{32}", did): abort(404)
        path = os.path.join(root, session.get("uid", "none"), did)
        if not os.path.isdir(path): abort(404, "Dataset not found.")
        return path

    def source(did):
        p = folder(did)
        return os.path.join(p, next(f for f in os.listdir(p) if f.startswith("original.")))

    @app.before_request
    def guard():
        if request.method != "GET" and request.headers.get("X-Requested-With") != "fetch":
            abort(403, "Missing request header.")

    @app.errorhandler(Exception)
    def error(e):
        if isinstance(e, HTTPException): return jsonify(error=e.description), e.code
        app.logger.exception(e)
        return jsonify(error="Processing failed. Check the file contents."), 500

    @app.get("/")
    def index(): return render_template("index.html")

    @app.post("/api/datasets/upload")
    def upload():
        f = request.files.get("file")
        ext = f.filename.rsplit(".", 1)[-1].lower() if f and "." in f.filename else ""
        if ext not in ("csv", "json", "xlsx", "xls"): abort(400, "Upload a CSV, JSON, XLSX or XLS file.")
        for old in os.listdir(root):
            p = os.path.join(root, old)
            if time.time() - os.path.getmtime(p) > 86400: shutil.rmtree(p, ignore_errors=True)
        uid = session.get("uid") or abort(401, "Log in first."); did = uuid.uuid4().hex
        path = os.path.join(root, uid, did); os.makedirs(path)
        f.save(os.path.join(path, "original." + ext))
        with open(os.path.join(path, "name.txt"), "w") as fh: fh.write(f.filename[:100])
        try: df = engine.load(source(did))
        except Exception as e:
            shutil.rmtree(path)
            abort(400, f"Could not read this file: {e}")
        return jsonify(id=did, profile=engine.profile(df), recommendations=engine.recommend(df), preview=engine.preview(df)), 201

    web.register(app, folder, source)

    @app.get("/api/datasets/<did>/download/<kind>")
    def download(did, kind):
        p = folder(did); clean = os.path.join(p, "clean.pkl")
        if not os.path.exists(clean): abort(409, "Clean the dataset first.")
        if kind == "report": return send_file(os.path.join(p, "report.json"), as_attachment=True)
        if kind == "pipeline":
            pipe = os.path.join(p, "pipeline.joblib")
            if not os.path.exists(pipe): abort(404, "No pipeline for this dataset.")
            return send_file(pipe, as_attachment=True)
        if kind not in ("csv", "xlsx", "json"): abort(404)
        df = pd.read_pickle(clean); buf = io.BytesIO()
        if kind != "json":  # block spreadsheet formula injection
            safe = lambda v: "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@")) else v
            df = df.apply(lambda s: s.map(safe) if engine.is_text(s) else s).rename(columns=safe)
        if kind == "csv": df.to_csv(buf, index=False)
        elif kind == "xlsx": df.to_excel(buf, index=False)
        else: df.to_json(buf, orient="records", date_format="iso")
        buf.seek(0)
        return send_file(buf, as_attachment=True, download_name="cleaned." + kind)
    return app
